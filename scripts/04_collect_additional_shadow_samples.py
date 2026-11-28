"""
Thu thập mẫu bổ sung "bóng che / chạm ổ gà" trên ảnh camera hành trình gắn trên xe (Dashcam).

Nguồn chính thức (chọn bằng --sources):

  ird_dashcam  "IRD-Dataset" (Iraqi Road Defect Dataset, v1.0.0, CC BY 4.0) — nhánh Dashcam
               Ahmed, Z. J., & Khafaji, H. K. (Zenodo, DOI: 10.5281/zenodo.21370736)
               https://zenodo.org/records/21370736
               Ảnh camera hành trình gắn trên xe nhìn dọc làn đường nhựa khô ban ngày (3840x2160),
               đã xóa chữ GPS overlay và ẩn danh biển số, có nhãn polygon ổ gà (lớp 3: D40_Pothole).
               Stream trực tiếp các file ảnh cần lấy từ archive Zenodo và cache gọn vào
               data/raw/external/ird_dataset/ (không cần lưu nguyên file zip 2.5 GB trên đĩa).

Với mỗi ảnh đã chọn (đã lọc trực quan + kiểm tra khoảng cách GPS >= 65m không trùng khung hình,
có bóng lan can / tường / cây / xe che hoặc cắt ngang ổ gà), script tạo thư mục
data/additional_shadow_samples/<sample_id>/ gồm:
    <sample_id>_RAW.jpg      ảnh gốc từ camera xe (giữ nguyên byte)
    <sample_id>_POTHOLE.png  mask ổ gà nhị phân (0/255), raster hóa từ nhãn polygon gốc
    <sample_id>_LANE.png     mask mặt đường NHÁP (mô hình hóa cả mặt nhựa nắng & mặt nhựa trong bóng xanh,
                             loại bầu trời, cây cối, xe màu) -> kiểm tra/tỉa lại bằng công cụ gán nhãn
    <sample_id>_SHADOW.png   KHÔNG tạo tự động -> vẽ tay bằng tools/shadow_annotator/app.py
File LANE/SHADOW đã có sẵn sẽ KHÔNG bị ghi đè. Các dòng tương ứng được cập nhật trong
data/metadata.csv với split = "extra", state = "EXT", route = "IRD".

Chạy lại an toàn nhiều lần:
    python scripts/04_collect_additional_shadow_samples.py
"""
import argparse
import struct
import subprocess
import shutil
import sys
import urllib.request
import zipfile
import zlib
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
OUT_DIR = DATA_DIR / "additional_shadow_samples"
EXT_RAW_DIR = DATA_DIR / "raw" / "external"
SPLIT_NAME = "extra"
UA = {"User-Agent": "Mozilla/5.0"}

# ---------------------------------------------------------------------------------------------
# 17 cảnh Dashcam đường nhựa khô ban ngày từ IRD-Dataset (3840x2160, cách nhau >= 65m theo GPS)
# Mỗi phần tử: (tên gốc không đuôi, ghi chú loại bóng & vị trí ổ gà)
# ---------------------------------------------------------------------------------------------
IRD_DASHCAM_SELECTED = [
    ("Dash_0002", "bóng sọc chéo của lan can cầu đổ qua ổ gà lớn tiền cảnh"),
    ("Dash_0073", "bóng hàng cây và bờ kè phủ rộng làn đường, che trọn ổ gà trái và cắt ổ gà phải"),
    ("Dash_0075", "mép bóng sắc cắt dọc chính giữa ổ gà bên trái, ổ gà nhỏ bên phải ngoài nắng"),
    ("Dash_0077", "ổ gà hình chữ V tiền cảnh chìm phần lớn trong bóng đậm, mép bóng cắt nhánh phải"),
    ("Dash_0079", "mép bóng chéo chạm sát và cắt qua cụm 2 ổ gà giữa làn đường"),
    ("Dash_0080", "bóng tường chắn ven đường kết hợp bóng xe đi ngang, mép bóng sắc cắt đôi ổ gà"),
    ("Dash_0083", "mép bóng cắt đôi ổ gà bên trái, cạnh ổ gà lớn bên phải nằm ngoài nắng"),
    ("Dash_0084", "bóng cây/biển báo ven đường kết hợp bóng xe phủ ngang qua ổ gà"),
    ("Dash_0087", "ổ gà ngang kéo dài bị mép bóng sắc cắt một phần ba bên trái"),
    ("Dash_0097", "ổ gà lớn hình chữ T tiền cảnh bị mép bóng sắc cắt đôi (nửa bóng đậm, nửa nắng)"),
    ("Dash_0112", "mép bóng chéo sắc nét cắt qua ổ gà dọc giữa mặt đường"),
    ("Dash_0119", "bóng xe sedan bạc kết hợp bóng đổ bên trái cắt trực tiếp qua cả 2 ổ gà"),
    ("Dash_0140", "ổ gà lớn nằm trọn trong bóng đậm bên trái, ổ gà nhỏ bên phải ngoài nắng"),
    ("Dash_0149", "cụm 3 ổ gà: 1 ổ gà rất lớn chìm trọn trong bóng đậm, 2 ổ gà bên phải ngoài nắng"),
    ("Dash_0249", "đường nội đô hai chiều, ổ gà nằm trọn trong vùng bóng đổ trước xe ngược chiều"),
    ("Dash_0801", "bóng dải chéo của lan can cầu phủ trực tiếp lên ổ gà bên trái làn đường"),
    ("Dash_0965", "bóng xe ô tô vàng ngược chiều đổ trực tiếp cắt đôi ổ gà tiền cảnh"),
]

IRD_LABELS_URL = "https://zenodo.org/records/21370736/files/IRD-Dataset_v1.0.0_labels_polygon.zip?download=1"
IRD_DASHCAM_ZIP_URL = "https://zenodo.org/records/21370736/files/IRD-Dataset_v1.0.0_images_Dashcam.zip?download=1"


# ---------------------------------------------------------------------------------------------
# Tiện ích tạo mask ổ gà & mask mặt đường nháp cho góc nhìn camera xe (dashcam)
# ---------------------------------------------------------------------------------------------
def fill_polys(shape, polys) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    for pts in polys:
        pts = np.asarray(pts, np.float32).reshape(-1, 2).round().astype(np.int32)
        if len(pts) >= 3:
            cv2.fillPoly(mask, [pts], 255)
    return mask


def draft_lane_mask(img_bgr: np.ndarray, pothole: np.ndarray) -> np.ndarray:
    """Mask mặt đường NHÁP thiết kế riêng cho ảnh camera gắn trên xe nhìn dọc làn đường:
    Mô hình hóa đồng thời 2 cụm màu mặt nhựa ở dải đáy ảnh (nhựa ngoài nắng ấm & nhựa trong bóng râm ánh xanh),
    loại bỏ bầu trời/đường chân trời, cây cỏ, tường chắn và xe cộ sặc sỡ, giữ vùng liên thông nối đáy ảnh."""
    H, W = img_bgr.shape[:2]
    sw, sh = 640, int(round(640 * H / W))
    small = cv2.resize(img_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(small, (7, 7), 0)
    hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(blur, cv2.COLOR_BGR2LAB).astype(np.float32)

    band = lab[int(0.68 * sh):int(0.98 * sh), int(0.06 * sw):int(0.94 * sw)]
    L_band = band[:, :, 0]
    p35 = np.percentile(L_band, 35)
    p65 = np.percentile(L_band, 65)
    dark_ab = band[L_band <= p35][:, 1:3]
    bright_ab = band[L_band >= p65][:, 1:3]

    def cluster_dist(pts_ab: np.ndarray) -> np.ndarray:
        med = np.median(pts_ab, axis=0)
        mad = np.maximum(np.median(np.abs(pts_ab - med), axis=0) * 1.4826, 6.0)
        return np.linalg.norm((lab[:, :, 1:3] - med) / mad, axis=2)

    ab_dist = np.minimum(cluster_dist(dark_ab), cluster_dist(bright_ab))

    h_ch, s_ch, v_ch = cv2.split(hsv)
    is_cool_shadow_hue = (h_ch >= 95) & (h_ch <= 132)
    vegetation = (h_ch >= 28) & (h_ch <= 94) & (s_ch >= 38)
    colorful_non_shadow = (~is_cool_shadow_hue) & (s_ch >= 52)
    oversaturated_blue = is_cool_shadow_hue & (s_ch >= 175)
    bright_sky_or_white_car = (v_ch >= 228) & (s_ch <= 35)
    above_horizon = np.arange(sh)[:, None] < int(0.12 * sh)

    road = (
        (ab_dist <= 4.2)
        & (~vegetation)
        & (~colorful_non_shadow)
        & (~oversaturated_blue)
        & (~bright_sky_or_white_car)
        & (~above_horizon)
    )
    road_u8 = (road.astype(np.uint8)) * 255

    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
    road_u8 = cv2.morphologyEx(road_u8, cv2.MORPH_OPEN, k_open)
    road_u8 = cv2.morphologyEx(road_u8, cv2.MORPH_CLOSE, k_close)

    n, labels, _, _ = cv2.connectedComponentsWithStats(road_u8, 8)
    bottom_strip = labels[int(0.82 * sh):, int(0.10 * sw):int(0.90 * sw)]
    vals, counts = np.unique(bottom_strip[bottom_strip > 0], return_counts=True)
    if len(vals) > 0:
        best_lbl = int(vals[int(np.argmax(counts))])
        road_u8 = ((labels == best_lbl).astype(np.uint8)) * 255

    cnts, _ = cv2.findContours(road_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(road_u8)
    cv2.drawContours(filled, cnts, -1, 255, -1)

    full_lane = cv2.resize(filled, (W, H), interpolation=cv2.INTER_NEAREST)
    return cv2.bitwise_or(full_lane, pothole)


def rel(p: Path) -> str:
    return p.relative_to(WORKSPACE_DIR).as_posix()


def write_sample(sid: str, raw_bytes: bytes, polys_fn, meta: dict, raw_ext: str = ".jpg") -> dict:
    """Ghi RAW/POTHOLE/LANE(nháp) cho 1 mẫu và trả về dòng metadata. Giữ nguyên LANE/SHADOW nếu đã có."""
    sdir = OUT_DIR / sid
    sdir.mkdir(parents=True, exist_ok=True)
    raw_path = sdir / f"{sid}_RAW{raw_ext}"
    raw_path.write_bytes(raw_bytes)
    img = cv2.imdecode(np.frombuffer(raw_bytes, np.uint8), cv2.IMREAD_COLOR)
    H, W = img.shape[:2]

    pothole = fill_polys((H, W), polys_fn(W, H))
    pothole_path = sdir / f"{sid}_POTHOLE.png"
    cv2.imwrite(str(pothole_path), pothole)

    lane_path = sdir / f"{sid}_LANE.png"
    if not lane_path.exists():
        cv2.imwrite(str(lane_path), draft_lane_mask(img, pothole))
    lane = cv2.imread(str(lane_path), cv2.IMREAD_GRAYSCALE)

    shadow_path = sdir / f"{sid}_SHADOW.png"
    n_cc, _ = cv2.connectedComponents((pothole > 0).astype(np.uint8), connectivity=8)
    lane_px, pot_px = int(np.count_nonzero(lane)), int(np.count_nonzero(pothole))
    print(f"  + {sid}: {W}x{H}, {n_cc - 1} ổ gà, SHADOW {'đã có' if shadow_path.exists() else 'CHƯA VẼ'}")
    return {
        "sample_id": sid,
        "state": "EXT",
        "route": meta["route"],
        "width": W,
        "height": H,
        "has_raw": True,
        "has_lane": True,
        "has_pothole": pot_px > 0,
        "has_crack": False,
        "lane_pixels": lane_px,
        "pothole_pixels": pot_px,
        "pothole_count": n_cc - 1,
        "crack_pixels": 0,
        "pothole_ratio_percent": round(pot_px / lane_px * 100, 4) if lane_px else 0.0,
        "raw_rel_path": rel(raw_path),
        "lane_rel_path": rel(lane_path),
        "pothole_rel_path": rel(pothole_path),
        "crack_rel_path": "",
        "split": SPLIT_NAME,
        "shadow_rel_path": rel(shadow_path) if shadow_path.exists() else "",
        "source": meta["source"],
        "source_file": meta["source_file"],
        "notes": meta["notes"],
    }


# ---------------------------------------------------------------------------------------------
# Bộ giải nén ZIP tuần tự qua luồng HTTP (hỗ trợ bit-3 data descriptor của Zenodo, dừng sớm ngay khi đủ ảnh)
# ---------------------------------------------------------------------------------------------
class _ZipStreamReader:
    def __init__(self, fp):
        self.fp = fp
        self.buf = bytearray()

    def fill_at_least(self, n: int) -> None:
        while len(self.buf) < n:
            chunk = self.fp.read(max(65536, n - len(self.buf)))
            if not chunk:
                raise EOFError("Unexpected EOF while streaming ZIP")
            self.buf.extend(chunk)

    def read_exact(self, n: int) -> bytes:
        self.fill_at_least(n)
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def skip_exact(self, n: int) -> None:
        rem = n
        if self.buf:
            take = min(len(self.buf), rem)
            del self.buf[:take]
            rem -= take
        while rem > 0:
            chunk = self.fp.read(min(1048576, rem))
            if not chunk:
                raise EOFError("Unexpected EOF while skipping ZIP entry")
            rem -= len(chunk)

    def read_deflate_descriptor(self, keep: bool, is_zip64: bool) -> bytes:
        dec = zlib.decompressobj(-15)
        chunks = [] if keep else None
        usize_actual = 0
        csize_actual = 0
        while not dec.eof:
            if not self.buf:
                chunk = self.fp.read(262144)
                if not chunk:
                    raise EOFError("Unexpected EOF inside deflate stream")
                self.buf.extend(chunk)
            inp = bytes(self.buf)
            self.buf.clear()
            out = dec.decompress(inp)
            csize_actual += len(inp) - len(dec.unused_data)
            usize_actual += len(out)
            if keep and out:
                chunks.append(out)
            if dec.unused_data:
                self.buf[:0] = dec.unused_data
        tail = dec.flush()
        if keep and tail:
            chunks.append(tail)
        usize_actual += len(tail)

        self.fill_at_least(4)
        if bytes(self.buf[:4]) == b"PK\x07\x08":
            del self.buf[:4]
        desc_sz = 20 if is_zip64 or csize_actual >= 0xFFFFFFFF or usize_actual >= 0xFFFFFFFF else 12
        self.fill_at_least(24)
        if bytes(self.buf[12:14]) == b"PK":
            del self.buf[:12]
        elif bytes(self.buf[20:22]) == b"PK":
            del self.buf[:20]
        else:
            del self.buf[:desc_sz]
        return b"".join(chunks) if keep else b""


def _download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    if curl_bin:
        subprocess.run([curl_bin, "-sSL", "--fail", url, "-o", str(dest)], check=True)
    else:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as resp:
            dest.write_bytes(resp.read())


def _stream_extract_needed_images(url: str, needed_filenames: set, cache_img_dir: Path) -> None:
    cache_img_dir.mkdir(parents=True, exist_ok=True)
    remaining = {fn for fn in needed_filenames if not (cache_img_dir / fn).exists()}
    if not remaining:
        return

    print(f"[*] Đang stream {len(remaining)} ảnh Dashcam từ Zenodo ({url})...")
    curl_bin = shutil.which("curl.exe") or shutil.which("curl")
    proc = None
    resp = None
    try:
        if curl_bin:
            proc = subprocess.Popen([curl_bin, "-sSL", url], stdout=subprocess.PIPE, bufsize=1024 * 1024)
            fp = proc.stdout
        else:
            req = urllib.request.Request(url, headers=UA)
            resp = urllib.request.urlopen(req, timeout=120)
            fp = resp

        sr = _ZipStreamReader(fp)
        while remaining:
            sig = sr.read_exact(4)
            if sig in (b"PK\x01\x02", b"PK\x05\x06"):
                break
            if sig != b"PK\x03\x04":
                raise RuntimeError(f"Invalid ZIP local header signature: {sig!r}")
            hdr = sr.read_exact(26)
            _, flag, method, _, _, _, csize, usize, namelen, extralen = struct.unpack("<HHHHHIIIHH", hdr)
            name = sr.read_exact(namelen).decode("utf-8", "replace")
            extra = sr.read_exact(extralen)

            is_zip64 = False
            if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF:
                pos = 0
                while pos + 4 <= len(extra):
                    eid, esz = struct.unpack("<HH", extra[pos:pos + 4])
                    edata = extra[pos + 4:pos + 4 + esz]
                    pos += 4 + esz
                    if eid == 0x0001:
                        is_zip64 = True
                        ep = 0
                        if usize == 0xFFFFFFFF and ep + 8 <= len(edata):
                            usize = struct.unpack("<Q", edata[ep:ep + 8])[0]
                            ep += 8
                        if csize == 0xFFFFFFFF and ep + 8 <= len(edata):
                            csize = struct.unpack("<Q", edata[ep:ep + 8])[0]
                            ep += 8

            base = name.split("/")[-1]
            want = base in remaining
            if flag & 0x08:
                if method == 8:
                    raw = sr.read_deflate_descriptor(keep=want, is_zip64=is_zip64)
                elif method == 0 and csize == 0 and usize == 0:
                    sr.fill_at_least(24)
                    if bytes(sr.buf[:4]) == b"PK\x07\x08":
                        del sr.buf[:4]
                    if bytes(sr.buf[12:14]) == b"PK":
                        del sr.buf[:12]
                    elif bytes(sr.buf[20:22]) == b"PK":
                        del sr.buf[:20]
                    raw = b""
                else:
                    raise RuntimeError(f"Unsupported flag=8 method={method} on {name}")
            else:
                if want:
                    cdata = sr.read_exact(csize)
                    raw = cdata if method == 0 else zlib.decompress(cdata, -15)
                else:
                    sr.skip_exact(csize)
                    raw = b""

            if want:
                (cache_img_dir / base).write_bytes(raw)
                remaining.remove(base)
                print(f"    -> Đã tải {base} (còn {len(remaining)} ảnh)")
    finally:
        if proc is not None:
            proc.terminate()
        if resp is not None:
            resp.close()


def collect_ird_dashcam() -> list:
    cache_dir = EXT_RAW_DIR / "ird_dataset"
    cache_img_dir = cache_dir / "images"
    labels_zip_path = cache_dir / "IRD-Dataset_v1.0.0_labels_polygon.zip"

    if not (labels_zip_path.exists() and zipfile.is_zipfile(labels_zip_path)):
        print(f"[*] Tải nhãn polygon IRD-Dataset: {IRD_LABELS_URL}")
        _download_file(IRD_LABELS_URL, labels_zip_path)

    needed_imgs = {f"{stem}.jpg" for stem, _ in IRD_DASHCAM_SELECTED}
    # Nếu người dùng đã có sẵn ảnh RAW trong data/additional_shadow_samples/, copy sang cache để khỏi tải lại
    for stem, _ in IRD_DASHCAM_SELECTED:
        sid = f"EXT_IRD_{stem}"
        existing_raw = OUT_DIR / sid / f"{sid}_RAW.jpg"
        cached_raw = cache_img_dir / f"{stem}.jpg"
        if existing_raw.exists() and not cached_raw.exists():
            cache_img_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(existing_raw, cached_raw)

    _stream_extract_needed_images(IRD_DASHCAM_ZIP_URL, needed_imgs, cache_img_dir)

    rows = []
    with zipfile.ZipFile(labels_zip_path) as zlbl:
        lbl_names = set(zlbl.namelist())
        for stem, note in IRD_DASHCAM_SELECTED:
            img_path = cache_img_dir / f"{stem}.jpg"
            lbl_entry = f"labels_polygon/{stem}.txt"
            if not img_path.exists() or lbl_entry not in lbl_names:
                print(f"[!] Thiếu dữ liệu cho {stem} — bỏ qua")
                continue
            lbl_text = zlbl.read(lbl_entry).decode("utf-8", errors="replace")

            def polys(W, H, lbl_text=lbl_text):
                out = []
                for line in lbl_text.splitlines():
                    parts = line.strip().split()
                    # Lớp 3 trong IRD-Dataset là D40_Pothole
                    if len(parts) >= 7 and parts[0] == "3":
                        coords = np.array([float(x) for x in parts[1:]], dtype=np.float32).reshape(-1, 2)
                        coords[:, 0] *= W
                        coords[:, 1] *= H
                        out.append(coords)
                return out

            sid = f"EXT_IRD_{stem}"
            rows.append(
                write_sample(
                    sid,
                    img_path.read_bytes(),
                    polys,
                    {
                        "route": "IRD",
                        "source": "zenodo_ird_dataset_dashcam_ccby4",
                        "source_file": f"images/{stem}.jpg",
                        "notes": note,
                    },
                )
            )
    return rows


SOURCES = {
    "ird_dashcam": collect_ird_dashcam,
}


def update_metadata(new_rows: list) -> None:
    if not METADATA_CSV.exists():
        print(f"[!] Chưa có {METADATA_CSV} — chạy scripts/02_prepare_metadata.py trước.")
        return
    df = pd.read_csv(METADATA_CSV)
    for col, default in [
        ("shadow_ratio_percent", 0.0),
        ("shadow_overlaps_pothole", False),
        ("shadow_tier", ""),
        ("shadow_rel_path", ""),
        ("source", "dnit_cracks_potholes_2020"),
        ("source_file", ""),
        ("notes", ""),
    ]:
        if col not in df.columns:
            df[col] = default

    new_df = pd.DataFrame(new_rows)
    # Bảo toàn thông tin tầng bóng đã tính của các mẫu extra cũ (nếu giữ nguyên sample_id),
    # đồng thời loại bỏ hoàn toàn các dòng extra không còn nằm trong danh sách được chọn.
    prev_extra = df[df["split"] == SPLIT_NAME].set_index("sample_id")
    for col in ("shadow_ratio_percent", "shadow_overlaps_pothole", "shadow_tier"):
        new_df[col] = [
            prev_extra.at[s, col] if s in prev_extra.index else (0.0 if "ratio" in col else False if "overlap" in col else "")
            for s in new_df["sample_id"]
        ]

    base_df = df[df["split"] != SPLIT_NAME]
    out = pd.concat([base_df, new_df[base_df.columns]], ignore_index=True)
    out.to_csv(METADATA_CSV, index=False, encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", nargs="+", default=list(SOURCES), choices=list(SOURCES))
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [r for s in args.sources for r in SOURCES[s]()]
    update_metadata(rows)

    done = sum(1 for r in rows if r["shadow_rel_path"])
    print(f"\n[+] {len(rows)} mẫu Dashcam bổ sung ({', '.join(args.sources)}) tại {rel(OUT_DIR)}/ — đã cập nhật {rel(METADATA_CSV)} (split='{SPLIT_NAME}')")
    print(f"    Đã có SHADOW: {done}/{len(rows)}. Việc tiếp theo:")
    print("    1) python tools/shadow_annotator/app.py  -> lọc 'Ảnh bổ sung (extra)', kiểm tra LANE nháp + vẽ SHADOW")
    print("    2) python scripts/03_calculate_tiers_from_masks.py")


if __name__ == "__main__":
    main()
