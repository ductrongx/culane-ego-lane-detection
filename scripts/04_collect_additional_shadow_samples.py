"""
Thu thập mẫu bổ sung "bóng che / chạm ổ gà" từ các bộ dữ liệu công khai khác.

Nguồn (chọn bằng --sources):

  keremberke   Roboflow "Pothole Detection - Dataset_90" (CC BY 4.0), mirror Hugging Face
               https://huggingface.co/datasets/keremberke/pothole-segmentation
               Ảnh điện thoại chụp mặt đường ban ngày, 640x640, nhãn polygon COCO.

  tsu_uav      Tarleton State University "UAVpotholes" (Springer 2023), GitHub Releases v1.0
               https://github.com/TSUrobotics/UAVpotholes/releases/tag/v1.0
               Tập ảnh ổ gà đường nhựa ban ngày (đã lọc dHash không trùng KRM), nhãn polygon YOLO.
               Đọc trực tiếp từng file cần dùng qua HTTP Range (không cần tải cả file zip ~2 GB).

  pavement_g7  "PavementDamagesG-7" (Cali, Colombia; Results in Engineering 2026), Mendeley Data
               https://doi.org/10.17632/yb65trwbd8.3
               Ảnh camera stereo ZED 2i gắn xe 1920x1080, mask phân vùng cấp pixel (Pothole RGB 42,125,209).
               Đọc trực tiếp qua HTTP Range (không cần tải cả file zip ~208 MB).

Với mỗi ảnh đã chọn (lọc bằng mắt: có bóng cây / cột / người che hoặc chạm ổ gà), tạo
data/additional_shadow_samples/<sample_id>/ gồm:
    <sample_id>_RAW.jpg      ảnh gốc (giữ nguyên byte)
    <sample_id>_POTHOLE.png  mask ổ gà, raster hóa từ polygon của bộ gốc
    <sample_id>_LANE.png     mask mặt đường NHÁP (tự động, loại cỏ/cây theo HSV) -> PHẢI kiểm tra/sửa tay
    <sample_id>_SHADOW.png   KHÔNG tạo ở đây -> vẽ tay bằng tools/shadow_annotator/app.py
File LANE/SHADOW đã có sẽ KHÔNG bị ghi đè. Các dòng tương ứng được thêm/cập nhật trong
data/metadata.csv với split = "extra", state = "EXT".

Chạy lại được nhiều lần. Nếu chạy lại 02_prepare_metadata.py (tạo metadata từ đầu) thì cần chạy lại
script này và 03_calculate_tiers_from_masks.py.

    python scripts/04_collect_additional_shadow_samples.py
"""
import argparse
import http.client
import json
import sys
import urllib.parse
import urllib.request
import zipfile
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
# Danh sách ảnh đã chọn: (split của bộ gốc, tên file gốc không đuôi, ghi chú loại bóng)
# ---------------------------------------------------------------------------------------------
KRM_SELECTED = [
    ("train", "img_0045", "bóng lá lốm đốm phủ ổ gà"),
    ("train", "img_0113", "bóng cây đậm phủ ổ gà"),
    ("train", "img_0089", "bóng dải (thân cây) cắt qua ổ gà"),
    ("train", "img_0062", "bóng cây phủ một phần ổ gà"),
    ("train", "img_0049", "mép bóng cây chạm ổ gà"),
    ("train", "img_0119", "bóng lá lốm đốm phủ 2 ổ gà"),
    ("train", "img_0082", "bóng dải cắt qua ổ gà"),
    ("train", "img_0004", "bóng lá lốm đốm phủ ổ gà"),
    ("train", "img_0112", "bóng cây đậm phủ ổ gà"),
    ("train", "img_0030", "bóng lá lốm đốm phủ ổ gà"),
    ("train", "img_0080", "ổ gà nằm trong vùng bóng lốm đốm"),
    ("train", "img_0095", "bóng lá nhạt lốm đốm"),
    ("train", "img_0011", "bóng cột điện / dây cắt qua ổ gà"),
    ("train", "img_0055", "bóng lá lốm đốm phủ ổ gà"),
    ("train", "img_0029", "bóng cây + bóng người chạm ổ gà"),
    ("train", "img_0056", "bóng lá lốm đốm phủ ổ gà"),
    ("train", "img_0021", "bóng người phủ ổ gà"),
    ("train", "img_0104", "bóng cây đậm phủ ổ gà"),
    ("train", "img_0076", "bóng lá lốm đốm"),
    ("train", "img_0028", "bóng thân cây sọc, ổ gà trong bóng"),
    ("train", "img_0085", "bóng lá lốm đốm phủ nhiều ổ gà"),
    ("train", "img_0013", "bóng lá lốm đốm phủ ổ gà"),
    ("valid", "img_0053", "bóng cây chạm ổ gà"),
    ("valid", "img_0050", "bóng lá lốm đốm phủ ổ gà"),
    ("valid", "img_0091", "bóng lá lốm đốm phủ ổ gà"),
    ("test", "img_0083", "bóng dải thân cây cắt qua ổ gà"),
    ("test", "img_0118", "bóng lá lốm đốm phủ ổ gà"),
]

# TSUrobotics/UAVpotholes (groundOnly_pothole): 20 ảnh lọc thủ công, dHash >= 17 so với KRM và nội bộ
TSU_SELECTED = [
    ("train", "potholes145", "góc nhìn đường nhựa, bóng tán cây lốm đốm phủ nhiều ổ gà"),
    ("val", "potholes43", "bóng cây đậm cắt ngang ổ gà chính trên đường nhựa"),
    ("train", "potholes165", "góc nhìn đường phố có xe đỗ, bóng tòa nhà/cây cắt qua ổ gà"),
    ("train", "potholes81", "góc nhìn đường nhựa nông thôn, bóng cây đậm phủ nhóm ổ gà"),
    ("train", "potholes33", "bóng cành cây cắt ngang 2 ổ gà trên đường nhựa nắng"),
    ("train", "potholes44", "bóng tán cây lớn phủ toàn bộ ổ gà"),
    ("train", "potholes58", "góc nhìn đường phố, bóng cây/hàng rào chéo chạm và phủ ổ gà"),
    ("val", "potholes160", "bóng cây/cột lớn phủ trọn ổ gà trên mặt đường nắng"),
    ("train", "potholes22", "làn đường nhựa có vạch, bóng đổ cắt ngang ổ gà"),
    ("val", "potholes69", "bóng cành cây phủ toàn bộ ổ gà trên mặt đường"),
    ("train", "potholes6", "bóng lá cây lốm đốm đậm phủ ổ gà"),
    ("val", "potholes36", "bóng cây phủ nửa trên mặt đường và cắt ngang ổ gà"),
    ("train", "potholes161", "bóng lá cây lốm đốm phủ trọn ổ gà"),
    ("train", "potholes90", "bóng lá cây đổ lên ổ gà trên mặt đường"),
    ("train", "potholes89", "bóng cây đậm cắt chéo sắc nét qua ổ gà"),
    ("val", "potholes153", "mặt đường vạch vàng đôi, bóng đổ phủ nửa phải và ổ gà"),
    ("train", "potholes149", "góc nhìn đường phố nhiều xe, bóng lề/tòa nhà phủ vùng ổ gà"),
    ("train", "potholes201", "bóng cây lớn phủ toàn bộ 2 ổ gà trên mặt đường nắng"),
    ("train", "potholes19", "bóng gầm xe ô tô chạm và phủ mép ổ gà"),
    ("train", "potholes134", "bóng tán cây đậm phủ trọn ổ gà"),
]

# PavementDamagesG-7 (Mendeley 10.17632/yb65trwbd8.3): 3 cảnh 1920x1080 camera gắn xe, không trùng lặp thời gian
G7_SELECTED = [
    ("img_15-23-34-448710_d", "152334", "camera gắn xe 1920x1080, bóng cột điện chéo chạm/cắt ổ gà"),
    ("img_15-23-14-430499_i", "152314", "camera gắn xe 1920x1080, bóng dải chéo sắc nét cắt ngang ổ gà"),
    ("img_15-22-11-982045_d", "152211", "camera gắn xe 1920x1080, bóng lá cây lốm đốm phủ lên các ổ gà"),
]


# ---------------------------------------------------------------------------------------------
# Tiện ích chung
# ---------------------------------------------------------------------------------------------
def fill_polys(shape, polys) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    for pts in polys:
        pts = np.asarray(pts, np.float32).reshape(-1, 2).round().astype(np.int32)
        if len(pts) >= 3:
            cv2.fillPoly(mask, [pts], 255)
    return mask


def draft_lane_mask(img_bgr: np.ndarray, pothole: np.ndarray) -> np.ndarray:
    """Mask mặt đường NHÁP: loại pixel thực vật (xanh lá), giữ thành phần liên thông lớn nhất, lấp lỗ.
    Chỉ là bản nháp để tiết kiệm thời gian — bắt buộc kiểm tra & sửa tay trên công cụ gán nhãn."""
    s = max(img_bgr.shape[:2]) / 640
    hsv = cv2.cvtColor(cv2.GaussianBlur(img_bgr, (7, 7), 0), cv2.COLOR_BGR2HSV)
    h, sat, v = cv2.split(hsv)
    vegetation = (h >= 30) & (h <= 95) & (sat >= 45) & (v >= 30)
    road = (~vegetation).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(15 * s) | 1,) * 2)
    road = cv2.morphologyEx(road, cv2.MORPH_OPEN, k)
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, k)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(road, 8)
    if n > 1:
        road = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8) * 255
    cs, _ = cv2.findContours(road, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(road)
    cv2.drawContours(filled, cs, -1, 255, -1)
    return cv2.bitwise_or(filled, pothole)  # ổ gà luôn thuộc mặt đường


def rel(p: Path) -> str:
    return p.relative_to(WORKSPACE_DIR).as_posix()


def write_sample(sid, raw_bytes, polys_fn, meta, raw_ext=".jpg", pothole_mask=None) -> dict:
    """Ghi RAW/POTHOLE/LANE(nháp) cho 1 mẫu và trả về dòng metadata. RAW giữ nguyên byte + đuôi gốc."""
    sdir = OUT_DIR / sid
    sdir.mkdir(parents=True, exist_ok=True)
    raw_path = sdir / f"{sid}_RAW{raw_ext}"
    raw_path.write_bytes(raw_bytes)
    img = cv2.imdecode(np.frombuffer(raw_bytes, np.uint8), cv2.IMREAD_COLOR)
    H, W = img.shape[:2]

    pothole = pothole_mask if pothole_mask is not None else fill_polys((H, W), polys_fn(W, H))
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
        "sample_id": sid, "state": "EXT", "route": meta["route"], "width": W, "height": H,
        "has_raw": True, "has_lane": True, "has_pothole": pot_px > 0, "has_crack": False,
        "lane_pixels": lane_px, "pothole_pixels": pot_px, "pothole_count": n_cc - 1, "crack_pixels": 0,
        "pothole_ratio_percent": round(pot_px / lane_px * 100, 4) if lane_px else 0.0,
        "raw_rel_path": rel(raw_path), "lane_rel_path": rel(lane_path), "pothole_rel_path": rel(pothole_path),
        "crack_rel_path": "", "split": SPLIT_NAME,
        "shadow_rel_path": rel(shadow_path) if shadow_path.exists() else "",
        "source": meta["source"], "source_file": meta["source_file"], "notes": meta["notes"],
    }


# ---------------------------------------------------------------------------------------------
# Nguồn: Roboflow Dataset_90 (mirror keremberke trên Hugging Face)
# ---------------------------------------------------------------------------------------------
KRM_BASE = "https://huggingface.co/datasets/keremberke/pothole-segmentation/resolve/main/data"


def collect_keremberke():
    dl = EXT_RAW_DIR / "keremberke_pothole_segmentation"
    dl.mkdir(parents=True, exist_ok=True)
    rows, splits = [], {}
    for split, stem, note in KRM_SELECTED:
        if split not in splits:
            dest = dl / f"{split}.zip"
            if not (dest.exists() and zipfile.is_zipfile(dest)):
                print(f"[*] Tải {KRM_BASE}/{split}.zip")
                req = urllib.request.Request(f"{KRM_BASE}/{split}.zip", headers=UA)
                dest.write_bytes(urllib.request.urlopen(req, timeout=120).read())
            z = zipfile.ZipFile(dest)
            coco = json.loads(z.read(next(n for n in z.namelist() if n.endswith(".json"))))
            anns = {}
            for a in coco["annotations"]:
                anns.setdefault(a["image_id"], []).append(a)
            by_stem = {im["file_name"].split("_jpg.rf.")[0]: (im, anns.get(im["id"], [])) for im in coco["images"]}
            splits[split] = (z, by_stem)
        z, by_stem = splits[split]
        if stem not in by_stem:
            print(f"[!] Không thấy {split}/{stem} — bỏ qua")
            continue
        im_info, a_list = by_stem[stem]

        def polys(W, H, a_list=a_list):
            return [seg for a in a_list if isinstance(a.get("segmentation"), list) for seg in a["segmentation"]]

        sid = f"EXT_KRM_{split}_{stem.replace('_', '')}"  # vd. EXT_KRM_train_img0045
        rows.append(write_sample(sid, z.read(im_info["file_name"]), polys, {
            "route": "KRM", "source": "roboflow_pothole_dataset90_ccby4",
            "source_file": f"{split}/{im_info['file_name']}", "notes": note}))
    return rows


class HttpRangeFile:
    """File-like object đọc file zip từ xa qua HTTP Range (keep-alive), không cần tải toàn bộ archive."""

    def __init__(self, url: str):
        self.pos = 0
        req = urllib.request.Request(url, headers={**UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            self.final_url = resp.geturl()
            self.size = int(resp.headers["Content-Range"].split("/")[-1])
        parsed = urllib.parse.urlparse(self.final_url)
        self.host = parsed.netloc
        self.path = parsed.path + ("?" + parsed.query if parsed.query else "")
        self.conn = http.client.HTTPSConnection(self.host, timeout=60)

    def seekable(self):
        return True

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            self.pos = offset
        elif whence == 1:
            self.pos += offset
        elif whence == 2:
            self.pos = self.size + offset
        return self.pos

    def tell(self) -> int:
        return self.pos

    def read(self, n: int = -1) -> bytes:
        if n == 0 or self.pos >= self.size:
            return b""
        end = self.size - 1 if n < 0 else min(self.size - 1, self.pos + n - 1)
        for _ in range(2):
            try:
                self.conn.request(
                    "GET", self.path,
                    headers={**UA, "Range": f"bytes={self.pos}-{end}", "Connection": "keep-alive"},
                )
                resp = self.conn.getresponse()
                data = resp.read()
                if resp.status in (200, 206):
                    self.pos += len(data)
                    return data
            except Exception:
                self.conn.close()
                self.conn = http.client.HTTPSConnection(self.host, timeout=60)
        raise RuntimeError(f"HTTP Range read failed at {self.pos}-{end}")

    def close(self):
        self.conn.close()


# ---------------------------------------------------------------------------------------------
# Nguồn: TSUrobotics UAVpotholes (Springer 2023, GitHub Releases v1.0)
# ---------------------------------------------------------------------------------------------
TSU_ZIP_URL = "https://github.com/TSUrobotics/UAVpotholes/releases/download/v1.0/UAVpotholes.zip"


def collect_tsu_uav():
    print(f"[*] Mở HTTP Range tới {TSU_ZIP_URL}")
    rf = HttpRangeFile(TSU_ZIP_URL)
    rows = []
    try:
        with zipfile.ZipFile(rf) as zf:
            names = set(zf.namelist())
            for split, stem, note in TSU_SELECTED:
                img_entry = f"YOLOv8/groundOnly_pothole/images/{split}/{stem}.jpg"
                lbl_entry = f"YOLOv8/groundOnly_pothole/labels/{split}/{stem}.txt"
                if img_entry not in names or lbl_entry not in names:
                    print(f"[!] Không thấy {img_entry} hoặc {lbl_entry} — bỏ qua")
                    continue
                lbl_text = zf.read(lbl_entry).decode("utf-8", errors="replace")

                def polys(W, H, lbl_text=lbl_text):
                    out = []
                    for line in lbl_text.splitlines():
                        parts = line.strip().split()
                        if len(parts) >= 7:
                            coords = np.array([float(x) for x in parts[1:]], dtype=np.float32).reshape(-1, 2)
                            coords[:, 0] *= W
                            coords[:, 1] *= H
                            out.append(coords)
                    return out

                sid = f"EXT_TSU_{split}_{stem}"
                rows.append(write_sample(sid, zf.read(img_entry), polys, {
                    "route": "TSU", "source": "tsurobotics_uavpotholes_springer2023",
                    "source_file": f"groundOnly_pothole/{split}/{stem}.jpg", "notes": note}))
    finally:
        rf.close()
    return rows


# ---------------------------------------------------------------------------------------------
# Nguồn: PavementDamagesG-7 (Cali, Colombia; Mendeley Data 10.17632/yb65trwbd8.3)
# ---------------------------------------------------------------------------------------------
G7_ZIP_URL = "https://data.mendeley.com/public-files/datasets/yb65trwbd8/files/cebc81ee-8f29-4ab0-95cd-188c35a090a7/file_downloaded"
G7_POTHOLE_BGR = np.array([209, 125, 42], dtype=np.uint8)  # RGB (42, 125, 209)


def collect_pavement_g7():
    print(f"[*] Mở HTTP Range tới {G7_ZIP_URL}")
    rf = HttpRangeFile(G7_ZIP_URL)
    rows = []
    try:
        with zipfile.ZipFile(rf) as zf:
            names = set(zf.namelist())
            for stem, short_id, note in G7_SELECTED:
                img_entry = f"IMAGES/{stem}.jpg"
                msk_entry = f"ANOTATION/{stem}.png"
                if img_entry not in names or msk_entry not in names:
                    print(f"[!] Không thấy {img_entry} hoặc {msk_entry} — bỏ qua")
                    continue
                msk_bgr = cv2.imdecode(np.frombuffer(zf.read(msk_entry), np.uint8), cv2.IMREAD_COLOR)
                pothole_bin = (np.all(msk_bgr == G7_POTHOLE_BGR, axis=2).astype(np.uint8)) * 255
                sid = f"EXT_G7_{short_id}"
                rows.append(write_sample(
                    sid, zf.read(img_entry), None,
                    {
                        "route": "G7", "source": "mendeley_pavement_damages_g7_2026",
                        "source_file": f"IMAGES/{stem}.jpg", "notes": note,
                    },
                    pothole_mask=pothole_bin,
                ))
    finally:
        rf.close()
    return rows


SOURCES = {
    "keremberke": collect_keremberke,
    "tsu_uav": collect_tsu_uav,
    "pavement_g7": collect_pavement_g7,
}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", nargs="+", choices=list(SOURCES), default=list(SOURCES))
    args = ap.parse_args()

    rows = []
    for name in args.sources:
        rows += SOURCES[name]()

    df = pd.read_csv(METADATA_CSV)
    for col in ("source", "source_file", "notes"):
        if col not in df.columns:
            df[col] = ""
    df["source"] = df["source"].fillna("").astype(object)
    df.loc[df["source"] == "", "source"] = "dnit_cracks_potholes_2020"

    new = pd.DataFrame(rows)
    old = df[df["sample_id"].isin(new["sample_id"])].set_index("sample_id")
    for col in ("shadow_ratio_percent", "shadow_overlaps_pothole", "shadow_tier"):  # giữ kết quả phân tầng cũ
        new[col] = new["sample_id"].map(old[col]) if col in old else np.nan
    df = df[~df["sample_id"].isin(new["sample_id"])]
    df = pd.concat([df, new[[c for c in df.columns if c in new.columns] +
                            [c for c in new.columns if c not in df.columns]]], ignore_index=True)
    df.to_csv(METADATA_CSV, index=False, encoding="utf-8")

    n_shadow = sum(1 for r in rows if r["shadow_rel_path"])
    print(f"\n[+] {len(rows)} mẫu bổ sung ({', '.join(args.sources)}) tại {rel(OUT_DIR)}/ "
          f"— đã cập nhật {rel(METADATA_CSV)} (split='{SPLIT_NAME}')")
    print(f"    Đã có SHADOW: {n_shadow}/{len(rows)}. Việc tiếp theo:")
    print("    1) python tools/shadow_annotator/app.py  -> lọc 'Ảnh bổ sung', sửa LANE nháp + vẽ SHADOW")
    print("    2) python scripts/03_calculate_tiers_from_masks.py")


if __name__ == "__main__":
    main()
