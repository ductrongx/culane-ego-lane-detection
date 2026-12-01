"""Tải thêm data làn đường (ngoài CULane của Đức) về hao_lane_detection/data/.

Nguồn (đã mở kiểm tra 2026-12-01):
- TuSimple, mirror Apache-2.0: https://huggingface.co/datasets/dotblue/TuSimple
  -> chỉ tải nhãn train (label_data_*.json) + N khung có nhãn.
- OpenLane (Waymo, CC BY-NC-SA 4.0, theo https://github.com/OpenDriveLab/OpenLane):
  mirror https://huggingface.co/datasets/AlayaNeW/OpenDriveLab___OpenLane
  -> đọc từng đoạn (HTTP Range) của zip nhãn 9,5 GB và tar ảnh validation ~5,5 GB, không tải cả file.

CULane: chạy scripts/06_prepare_culane.py của Đức rồi chuyển dev/, eval/, manifest.csv vào data/culane/.
"""
import io
import json
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
TUSIMPLE_LABELS = ["label_data_0313.json", "label_data_0531.json", "label_data_0601.json"]
TUSIMPLE_API = "https://huggingface.co/api/datasets/dotblue/TuSimple/tree/main/"
TUSIMPLE_BASE = "https://huggingface.co/datasets/dotblue/TuSimple/resolve/main/"
OPENLANE_BASE = "https://huggingface.co/datasets/AlayaNeW/OpenDriveLab___OpenLane/resolve/main/raw/"
OPENLANE_TARS = ["images_validation_0.tar", "images_validation_1.tar", "images_validation_2.tar"]


class HttpRangeFile(io.RawIOBase):
    """File chỉ-đọc, seek được, trên một URL hỗ trợ HTTP Range: mỗi read() là một request lấy đúng đoạn byte cần."""

    def __init__(self, url):
        """Hỏi 1 byte đầu để lấy URL sau redirect và tổng kích thước file."""
        super().__init__()
        request = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            self.url = response.url
            self.size = int(response.headers["Content-Range"].rsplit("/", 1)[1])
        self.position = 0

    def readable(self):
        """Luôn đọc được."""
        return True

    def seekable(self):
        """Luôn seek được (seek chỉ đổi vị trí, chưa tải gì)."""
        return True

    def tell(self):
        """Vị trí hiện tại."""
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        """Đổi vị trí đọc theo whence (đầu / hiện tại / cuối file)."""
        self.position = (0, self.position, self.size)[whence] + offset
        return self.position

    def readinto(self, buffer):
        """Tải đoạn [position, position + len(buffer)) và chép vào buffer."""
        end = min(self.size, self.position + len(buffer))
        if end <= self.position:
            return 0
        request = urllib.request.Request(self.url, headers={"Range": f"bytes={self.position}-{end - 1}"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
        buffer[:len(data)] = data
        self.position += len(data)
        return len(data)


def download_file(url, dest):
    """Tải url về dest nếu chưa có; trả về dest."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.rename(dest)
    return dest


def list_mirror_clip_dirs():
    """Trả về tập thư mục clip mà mirror TuSimple liệt kê (API trả tối đa 100 mục / thư mục con)."""
    dirs = set()
    for sub in ["0313-1", "0313-2", "0531", "0601"]:
        with urllib.request.urlopen(TUSIMPLE_API + "clips/" + sub) as resp:
            dirs |= {item["path"] for item in json.load(resp)}
    return dirs


def download_tusimple_subset(n_frames):
    """Tải nhãn train TuSimple và n_frames ảnh có nhãn, chọn đều trong các clip mirror có."""
    out = DATA_DIR / "tusimple"
    records = []
    for name in TUSIMPLE_LABELS:
        path = download_file(TUSIMPLE_BASE + name, out / name)
        records += [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    listed = list_mirror_clip_dirs()
    records = [r for r in records if r["raw_file"].rsplit("/", 1)[0] in listed]
    step = max(1, len(records) // n_frames)
    chosen = []
    for rec in records[::step]:
        if len(chosen) == n_frames:
            break
        try:
            download_file(TUSIMPLE_BASE + rec["raw_file"], out / rec["raw_file"])
        except urllib.error.HTTPError as err:  # mirror không đủ mọi clip
            print(f"\nbỏ qua {rec['raw_file']}: {err.code}")
            continue
        chosen.append(rec)
        print(f"\rTuSimple {len(chosen)}/{n_frames}", end="", flush=True)
    (out / "subset_label.json").write_text("\n".join(json.dumps(r) for r in chosen))
    print("\nTuSimple ok:", out, f"({len(chosen)} frames)")


def first_image_after(tar_file, offset, span=3 << 20):
    """Đọc span byte từ offset (căn 512), tìm header tar đầu tiên rồi trả về (tên, bytes) của ảnh .jpg đầu tiên đọc trọn."""
    offset -= offset % 512
    tar_file.seek(offset)
    chunk = tar_file.read(span)
    for start in range(0, len(chunk) - 512, 512):
        if chunk[start + 257:start + 262] != b"ustar":  # chữ ký header tar
            continue
        try:
            with tarfile.open(fileobj=io.BytesIO(chunk[start:]), mode="r|") as stream:
                for member in stream:
                    if member.isfile() and member.name.endswith(".jpg"):
                        return member.name, stream.extractfile(member).read()
        except (tarfile.TarError, EOFError):  # ảnh bị cắt ở cuối chunk
            pass
        return None
    return None


def download_openlane_subset(per_tar):
    """Lấy per_tar ảnh trải đều trong mỗi tar validation + nhãn 2D tương ứng; đánh dấu ảnh thuộc test/curve_case."""
    out = DATA_DIR / "openlane"
    labels = zipfile.ZipFile(io.BufferedReader(HttpRangeFile(OPENLANE_BASE + "lane3d_1000_v1.2.zip"), 1 << 20))
    names = set(labels.namelist())
    curve = {"/".join(n.split("/")[-2:]) for n in names if "/curve_case/" in n and n.endswith(".json")}
    records, seen = [], set()
    for tar_name in OPENLANE_TARS:
        tar_file = HttpRangeFile(OPENLANE_BASE + tar_name)
        for k in range(per_tar):
            found = first_image_after(tar_file, int(tar_file.size * (k + 0.5) / per_tar))
            if found is None:
                continue
            member, image_bytes = found
            segment, frame = member.split("/")[-2:]
            key = f"{segment}/{Path(frame).stem}.json"
            label_name = f"lane3d_1000/validation/{key}"
            if key in seen or label_name not in names:
                continue
            seen.add(key)
            image_path = out / "images" / segment / frame
            image_path.parent.mkdir(parents=True, exist_ok=True)
            image_path.write_bytes(image_bytes)
            label = json.loads(labels.read(label_name))
            lanes = [lane["uv"] for lane in label["lane_lines"]]
            records.append({"image": str(image_path.relative_to(out)), "segment": segment,
                            "curve_case": key in curve, "lanes_uv": lanes})
            print(f"\rOpenLane {tar_name} {k + 1}/{per_tar} -> {len(records)} ảnh", end="", flush=True)
    (out / "subset_label.json").write_text("\n".join(json.dumps(r) for r in records))
    print("\nOpenLane ok:", out, f"({len(records)} frames, {sum(r['curve_case'] for r in records)} curve_case)")


if __name__ == "__main__":
    n_tusimple = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    openlane_per_tar = int(sys.argv[2]) if len(sys.argv) > 2 else 80
    download_tusimple_subset(n_tusimple)
    download_openlane_subset(openlane_per_tar)
