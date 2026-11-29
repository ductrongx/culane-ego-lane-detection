"""
Thu thập mẫu bổ sung "bóng che / chạm ổ gà" trên ảnh camera hành trình gắn trên xe (Dashcam).

Nguồn chính thức (mặc định tải cả hai; chọn riêng bằng --sources):

  ird_dashcam  "IRD-Dataset" (Iraqi Road Defect Dataset, v1.0.0, CC BY 4.0) — nhánh Dashcam
               Ahmed, Z. J., & Khafaji, H. K. (Zenodo, DOI: 10.5281/zenodo.21370736)
               https://zenodo.org/records/21370736
               Ảnh camera hành trình gắn trên xe nhìn dọc làn đường nhựa khô ban ngày (3840x2160),
               đã xóa chữ GPS overlay và ẩn danh biển số, có nhãn polygon ổ gà (lớp 3: D40_Pothole).
               Stream trực tiếp các file ảnh cần lấy từ archive Zenodo và cache gọn vào
               data/raw/external/ird_dataset/ (không cần lưu nguyên file zip 2.5 GB trên đĩa).

  hrp4k        70 ảnh cố định từ Zenodo, DOI: 10.5281/zenodo.17522874.

Ảnh RAW, LANE, POTHOLE lưu tại data/additional_shadow_samples/<sample_id>/.
Mask SHADOW lưu tại data/shadow_masks/. Mask đen chưa vẽ dùng tên chuẩn và có dấu nhận biết trong PNG.
Dùng script 03 để dựng metadata và script 04 để tính tầng.

    python scripts/02_collect_additional_shadow_samples.py
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import NamedTemporaryFile
import urllib.request
import zipfile
import zlib

import cv2
import numpy as np

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
OUT_DIR = DATA_DIR / "additional_shadow_samples"
LEGACY_SAMPLE_DIR = DATA_DIR / "raw" / "Dataset"
SHADOW_DIR = DATA_DIR / "shadow_masks"
EXT_RAW_DIR = DATA_DIR / "raw" / "external"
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


def write_sample(sid, raw_bytes, polygon_labels):
    folder = OUT_DIR / sid
    raw = folder / f"{sid}_RAW.jpg"
    write_bytes(raw, raw_bytes)
    img = cv2.imdecode(np.frombuffer(raw_bytes, np.uint8), cv2.IMREAD_COLOR)
    height, width = img.shape[:2]
    polys = []
    for line in polygon_labels.splitlines():
        parts = line.split()
        if len(parts) >= 7 and parts[0] == "3":
            coords = np.array([float(x) for x in parts[1:]], dtype=np.float32).reshape(-1, 2)
            polys.append(coords * [width, height])

    pothole = folder / f"{sid}_POTHOLE.png"
    if not pothole.exists():
        cv2.imwrite(str(pothole), fill_polys((height, width), polys))
    lane = folder / f"{sid}_LANE.png"
    if not lane.exists():
        pothole_mask = cv2.imread(str(pothole), cv2.IMREAD_GRAYSCALE)
        cv2.imwrite(str(lane), draft_lane_mask(img, pothole_mask))
    prepare_blank_masks(raw, sid, raw_bytes, SHADOW_DIR)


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


def collect_ird_dashcam() -> int:
    waiting = {}
    for stem, _ in IRD_DASHCAM_SELECTED:
        sid = f"EXT_IRD_{stem}"
        folder = OUT_DIR / sid
        legacy = LEGACY_SAMPLE_DIR / sid
        copy_legacy_masks(sid, legacy, folder, SHADOW_DIR)
        copy_legacy_masks(sid, folder, folder, SHADOW_DIR)
        raw = folder / f"{sid}_RAW.jpg"
        legacy_raw = legacy / raw.name
        if not raw.exists() and legacy_raw.is_file():
            write_bytes(raw, legacy_raw.read_bytes())
        if all(path.is_file() for path in (raw, folder / f"{sid}_LANE.png", folder / f"{sid}_POTHOLE.png")):
            prepare_blank_masks(raw, sid, raw.read_bytes(), SHADOW_DIR)
        else:
            waiting[stem] = raw
    if not waiting:
        return len(IRD_DASHCAM_SELECTED)

    cache_dir = EXT_RAW_DIR / "ird_dataset"
    cache_img_dir = cache_dir / "images"
    labels_zip_path = cache_dir / "IRD-Dataset_v1.0.0_labels_polygon.zip"
    if not zipfile.is_zipfile(labels_zip_path):
        print(f"[*] Tải nhãn polygon IRD-Dataset: {IRD_LABELS_URL}")
        _download_file(IRD_LABELS_URL, labels_zip_path)
    required = {f"{stem}.jpg" for stem, raw in waiting.items() if not raw.is_file()}
    _stream_extract_needed_images(IRD_DASHCAM_ZIP_URL, required, cache_img_dir)

    count = len(IRD_DASHCAM_SELECTED) - len(waiting)
    with zipfile.ZipFile(labels_zip_path) as labels:
        available = set(labels.namelist())
        for stem, raw in waiting.items():
            image = raw if raw.is_file() else cache_img_dir / f"{stem}.jpg"
            entry = f"labels_polygon/{stem}.txt"
            if not image.is_file() or entry not in available:
                print(f"[!] Thiếu dữ liệu cho {stem}")
                continue
            write_sample(raw.parent.name, image.read_bytes(), labels.read(entry).decode("utf-8"))
            count += 1
    return count


HRP4K_CACHE_DIR = EXT_RAW_DIR / "hrp4k"
HRP4K_ARCHIVE_URL = "https://zenodo.org/records/17522874/files/HRP4K.zip?download=1"


HRP4K_SAMPLES = {
    "HRP_016": (
        "HRP4K/train/images/1484.jpg",
        "8f21890e0765b5a9a9ba61ba7c84c2abaabe982c1ffae17be744c73655dd0466",
    ),
    "HRP_029": (
        "HRP4K/train/images/1908.jpg",
        "e0b329e1a307a8a4879f70903a7c80cca66d56c0a53daca824a487f8ce46851c",
    ),
    "HRP_051": (
        "HRP4K/valid/images/20567.jpg",
        "1bc4483bf7522ce00cbdf9c80b7257a2b63c98f8cc47a01f88bd51413c03cc17",
    ),
    "HRP_065": (
        "HRP4K/train/images/2200.jpg",
        "6a2120de4a44ace9aefb17f5012bdccc0295b5e882725ac9a7a7836a8692d4d8",
    ),
    "HRP_069": (
        "HRP4K/train/images/260.jpg",
        "d6d04d133374b5e8d1b8e6dea30becaadb6bf90cfa5c28cb499270db0450932b",
    ),
    "HRP_078": (
        "HRP4K/test/images/30252.jpg",
        "d85bd574c05fc8c421780131450e5eae93e2638cbd9afef45b9b6ff91d3b8434",
    ),
    "HRP_080": (
        "HRP4K/test/images/30323.jpg",
        "d5a054953e356d1a9c1375e75fc8d66396a0b1a5b192476d25b0b5a0a6fdffee",
    ),
    "HRP_106": (
        "HRP4K/train/images/580.jpg",
        "417bbc5c10b4de82008e6aeb000850003d452def6b1cef7735321b54ae374cbe",
    ),
    "HRP_115": (
        "HRP4K/train/images/848.jpg",
        "ac582106f4f654b269c828ff3cab4798683839ba945d5f718e23125243243201",
    ),
    "HRP_X004": (
        "HRP4K/train/images/66.jpg",
        "db178affff23d51b5dcba892a1f23d740fa90d6d3060330783d14289e9289115",
    ),
    "HRP_X005": (
        "HRP4K/train/images/91.jpg",
        "e1936e4d81f4e4e8885ecb3a42b4b33f741dfd2a324199f590830e838aa67aa6",
    ),
    "HRP_X039": (
        "HRP4K/train/images/893.jpg",
        "a236ed59a372eb590432f42a6a93930a632ddf1d7855645bcf6e7478bb3ae4af",
    ),
    "HRP_X041": (
        "HRP4K/train/images/929.jpg",
        "3ec52c52735deea533b974ebba6521a5dcfa3ccbc53915a2d8e0c8541a2b2bb4",
    ),
    "HRP_X045": (
        "HRP4K/train/images/1039.jpg",
        "c028ee907c562c13d6ba829938d161fff0b17d97b096e5a1e7fa3fa314d410ef",
    ),
    "HRP_X049": (
        "HRP4K/train/images/1115.jpg",
        "9794080b8a9ea032f4932858832cb9109a91392078906547d61a1dbfb766c8e5",
    ),
    "HRP_X050": (
        "HRP4K/train/images/1162.jpg",
        "3cfaaceab723631568e0a63cb662a80bd521ffb69d17b12190f5e78044f17609",
    ),
    "HRP_X054": (
        "HRP4K/train/images/1291.jpg",
        "62c861c89ae5628b635aec2272d8f6e0fb2fefb723c6e6f8dae63c68a983efd1",
    ),
    "HRP_X064": (
        "HRP4K/train/images/1516.jpg",
        "6dfabc1b82b51e2bb3cda01a27b308886c4ee3b64e545c7f563ed32d533d6251",
    ),
    "HRP_X070": (
        "HRP4K/train/images/1665.jpg",
        "ecbba391ddda85db231dc0168c5641c00968b8a1c0193f1065055942b9526cb1",
    ),
    "HRP_X085": (
        "HRP4K/train/images/2043.jpg",
        "d0b02ee5fe936890d9e8ab86ff9f1aeb5ae84b81f9036e21f71c9f96088842e7",
    ),
    "HRP_X092": (
        "HRP4K/train/images/2210.jpg",
        "2811672e76b50dc7650e392972ab077826a55c529a60854c267ffdc46d2f9978",
    ),
    "HRP_X093": (
        "HRP4K/train/images/2247.jpg",
        "714d769088483d537e8bea93e265b43276db7c3bb4268caafac7ee5c4f68b72d",
    ),
    "HRP_X095": (
        "HRP4K/valid/images/20015.jpg",
        "e8ff9df08d90e5ca72c22f7ab43972e110bde8dd620475ceaf421b43d8137593",
    ),
    "HRP_X122": (
        "HRP4K/valid/images/20518.jpg",
        "54677a1ebbe6e125b69b81a2c9e94df30e526a67a5d141e7eaf68c1e5693b1f8",
    ),
    "HRP_X128": (
        "HRP4K/valid/images/20639.jpg",
        "b38bd4083d32e135f74c14781a3d83cb354d56032fe42499ccc0f343a8734cc4",
    ),
    "HRP_X140": (
        "HRP4K/valid/images/20857.jpg",
        "b25592696dd662468c72c2bd3166697a720e48d24bb58ef8fedb0b1ac2bcfe15",
    ),
    "HRP_X151": (
        "HRP4K/test/images/30205.jpg",
        "951f67daa9d91b0adeb77eaa889e1cc2c129aa68f0bfc17e901a1f45ffc4a693",
    ),
    "HRP_X166": (
        "HRP4K/test/images/30534.jpg",
        "c21bd0f6b054986bb145464348b31a74f767bed4ddb284af697f355926df6c53",
    ),
    "HRP_X178": (
        "HRP4K/test/images/30854.jpg",
        "69c1fd219c99428dffea61e7374fa6cde69681aa83934cd6f7c616141539b94f",
    ),
    "HRP4K_196": (
        "HRP4K/train/images/196.jpg",
        "1d0720c4b5754b78ee2e1c286ff41e1a1150eaef32b0892d98d3a5a49b7b80f0",
    ),
    "HRP4K_20380": (
        "HRP4K/valid/images/20380.jpg",
        "7f9df36d064e375ccdfd501b6ccaae03f48c8f9b88f5173a057b8c7e8adc23bd",
    ),
    "HRP4K_1992": (
        "HRP4K/train/images/1992.jpg",
        "01655880c1fcc573984b3688f40be421dba829dd500786848c837db4d931841e",
    ),
    "HRP4K_242": (
        "HRP4K/train/images/242.jpg",
        "d27c93b48a95689790880b04d4ad117998371506926b7825d8c4c8011ac4b90d",
    ),
    "HRP4K_2231": (
        "HRP4K/train/images/2231.jpg",
        "962b4ba2d36d01068d29cb7ba012f3233d7af135e660e0c9ff88cb79ec17cdee",
    ),
    "HRP4K_30327": (
        "HRP4K/test/images/30327.jpg",
        "cafb25dd34e8bba25c79b135093b106f9b038e0ed916f39c518251b4ab5f604a",
    ),
    "HRP4K_1618": (
        "HRP4K/train/images/1618.jpg",
        "c8ecf97862682a6ca5808231abb94a44ca38b853fb16ceab5d2447bef46bbdfd",
    ),
    "HRP4K_1858": (
        "HRP4K/train/images/1858.jpg",
        "5e4cb40815e22059e33a644c27d0d2605817f9041ef952e82082e3c491b82c3b",
    ),
    "HRP4K_1043": (
        "HRP4K/train/images/1043.jpg",
        "58d6dd454c27175d226d29f2b4a10e2e248b1f4bcda08162540e885acea71417",
    ),
    "HRP4K_949": (
        "HRP4K/train/images/949.jpg",
        "a69f3e38eb7d30295c92794f1463c2e5c6d9f73c0d557504b1616fa467993235",
    ),
    "HRP4K_824": (
        "HRP4K/train/images/824.jpg",
        "b7cb9bff5345b8a77980e4341855f2594a3e7ac8eb066ba6c39bc1042b6a35cf",
    ),
    "HRP4K_1197": (
        "HRP4K/train/images/1197.jpg",
        "d644ed0437c466440c2600462b767546ac7e63063dee4e3a56e34587a3bbf9e9",
    ),
    "HRP4K_1279": (
        "HRP4K/train/images/1279.jpg",
        "e7c79726413cde0d5b1680194b79e8028cb0e4c584d60792a6a1d408cadeb57e",
    ),
    "HRP4K_1911": (
        "HRP4K/train/images/1911.jpg",
        "70a1015d901eedf4dab5fc840220599b7a09554fa56b03a7f34473a7b1d6cdf7",
    ),
    "HRP4K_1310": (
        "HRP4K/train/images/1310.jpg",
        "f25f97b6bc8bbb50ee04579d96312cd0cc872c2250676afef04277164e28b526",
    ),
    "HRP4K_71": (
        "HRP4K/train/images/71.jpg",
        "fdb5505f861d31cc3b5971d86d544a2dcd94ca20d3c2535b2c831cf8486f53ad",
    ),
    "HRP4K_1122": (
        "HRP4K/train/images/1122.jpg",
        "e33db5ddefe28b24884920129664874fbd4a608178afb7260d6906fd356bd05e",
    ),
    "HRP4K_383": (
        "HRP4K/train/images/383.jpg",
        "358d729681d42e14c963cc306cc1f26dc6f279cbdf32ae78a3f4200526a9e839",
    ),
    "HRP4K_159": (
        "HRP4K/train/images/159.jpg",
        "c2dabafed3f28555513006ba61868c726cd73290c679cbe4dd1f97e3ab133689",
    ),
    "HRP4K_862": (
        "HRP4K/train/images/862.jpg",
        "43c98ce66c84eca6bec08be7e5774155251490bf2fb3dcfd5759af3cb2d2c30d",
    ),
    "HRP4K_20360": (
        "HRP4K/valid/images/20360.jpg",
        "1a2eb0f06ec6ec968831561997439fbb77d34efc95c1bd6a1c8d20d1b84ed70a",
    ),
    "HRP4K_20210": (
        "HRP4K/valid/images/20210.jpg",
        "642b016ee9144bb30ef3cefafc1f9593e422680bdb5bc8319880d993ce3424f0",
    ),
    "HRP4K_20490": (
        "HRP4K/valid/images/20490.jpg",
        "72610774da06acb1ca8f1721039e2db9aaae779eb73ead59e787f56caf0f6fe2",
    ),
    "HRP4K_20755": (
        "HRP4K/valid/images/20755.jpg",
        "0afc413f82de063f5e7e9cead390b67e446e18abe8026678549d2b940e60daae",
    ),
    "HRP4K_1420": (
        "HRP4K/train/images/1420.jpg",
        "02d368363f1ad1eaa164f27441bc3700e4c3e55b6cbc07c63b023fea988ba135",
    ),
    "HRP4K_20454": (
        "HRP4K/valid/images/20454.jpg",
        "34f2ad15e9d4c70e0fd6bd29ea22d372ca49a863da7203f8381239e36bc404a4",
    ),
    "HRP4K_217": (
        "HRP4K/train/images/217.jpg",
        "c77a290526532acb920c1e2a450bc39e8784dcf4c69b348edacaf517f29eaa35",
    ),
    "HRP4K_2054": (
        "HRP4K/train/images/2054.jpg",
        "43703291df00bd003ba6c6b4f18f6661c8acf2d7ec6628c39cd5cbef10375de7",
    ),
    "HRP4K_190": (
        "HRP4K/train/images/190.jpg",
        "d63ab410544dd3b8d464e1978fb2ba38139d23a083d21ae14861020cfed0862d",
    ),
    "HRP4K_1049": (
        "HRP4K/train/images/1049.jpg",
        "3367c55f7c96d55c303283bf40b430adec92a0cb484b5f9f8cf7902c0a4e5075",
    ),
    "HRP4K_910": (
        "HRP4K/train/images/910.jpg",
        "0ac83e5ab4acfa04cc8b2e66cd6fd127a1c35ff97addd4da6b0288471b306a16",
    ),
    "HRP4K_20708": (
        "HRP4K/valid/images/20708.jpg",
        "e231f43422f7e07e4afcb07899c613cc27d119b90cb0aed0bce5b91105c14e91",
    ),
    "HRP4K_2111": (
        "HRP4K/train/images/2111.jpg",
        "456dcdf092df0553e0046585dc7500d5c124cf9b1578ce66675c9ea0eeb1a390",
    ),
    "HRP4K_30230": (
        "HRP4K/test/images/30230.jpg",
        "dfd59d17c1b1ff3451c31b7d5a0d715d0634d23c2b328fb6b6afba274d76c31a",
    ),
    "HRP4K_1191": (
        "HRP4K/train/images/1191.jpg",
        "2d2f890f65b69a869c202b5aed54dfbdecc78396b5bfab00c8206adc7837376a",
    ),
    "HRP4K_1637": (
        "HRP4K/train/images/1637.jpg",
        "c4dd89ecb492832d56c15a7995add2b6e81889530370b74bcefd437608b65156",
    ),
    "HRP4K_20504": (
        "HRP4K/valid/images/20504.jpg",
        "09d36707b3fb555ab1e872a20d0c1f5fcd785e2f25baf9a5ea0c9a4927b7fa16",
    ),
    "HRP4K_1636": (
        "HRP4K/train/images/1636.jpg",
        "2ba57c89a06ec96612131adeb3568cfdd063f20f2245a63805ca567404d25bd5",
    ),
    "HRP4K_628": (
        "HRP4K/train/images/628.jpg",
        "f642a94f5b72bcbb6ab32c1f79f34bad4869344b01c510a9673f7ef7173ebcf4",
    ),
    "HRP4K_20685": (
        "HRP4K/valid/images/20685.jpg",
        "a124071ee918c95c8f7cbb3f3ccb2d288b05900179a173a8d08ddb6a6e18ca29",
    ),
    "HRP4K_20698": (
        "HRP4K/valid/images/20698.jpg",
        "6eaba24af39fec51bc91648dbfad389ff4745f57aead1685125450800e0d22af",
    ),
}


class RangeArchive(io.RawIOBase):
    """Read requested byte ranges without downloading the full public ZIP."""

    def __init__(self, url):
        self.url = url
        self.position = 0
        self.curl = shutil.which("curl.exe") or shutil.which("curl")
        if not self.curl:
            raise RuntimeError("curl is required for remote download. Use --archive with a local ZIP.")
        _, total = self.fetch(0, 0)
        self.size = total

    def fetch(self, start, end):
        marker = b"\nRANGE:"
        response = subprocess.run(
            [self.curl, "--fail", "--silent", "--show-error", "--location",
             "--retry", "2", "--retry-max-time", "65", "--max-time", "35",
             "--max-filesize", str(end - start + 1),
             "--range", f"{start}-{end}", "--write-out",
             "\nRANGE:%{http_code}:%header{content-range}", self.url],
            check=True, capture_output=True,
        ).stdout
        data, _, trailer = response.rpartition(marker)
        match = re.fullmatch(rb"206:bytes (\d+)-(\d+)/(\d+)", trailer)
        if not match or tuple(map(int, match.groups()[:2])) != (start, end) or len(data) != end - start + 1:
            raise RuntimeError(f"Source did not return the requested HTTP range {start}-{end}")
        return data, int(match[3])

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = (0, self.position, self.size)[whence] + offset
        return self.position

    def read(self, count=-1):
        available = self.size - self.position
        count = available if count < 0 else min(available, count)
        if count <= 0:
            return b""
        data, _ = self.fetch(self.position, self.position + count - 1)
        self.position += count
        return data

    def compressed_member(self, entry, next_offset):
        # ZIP local header and its variable fields precede the compressed payload.
        block, _ = self.fetch(entry.header_offset, next_offset - 1)
        name_length, extra_length = struct.unpack_from("<HH", block, 26)
        start = 30 + name_length + extra_length
        data = block[start:start + entry.compress_size]
        if entry.compress_type == zipfile.ZIP_DEFLATED:
            data = zlib.decompress(data, -zlib.MAX_WBITS)
        elif entry.compress_type != zipfile.ZIP_STORED:
            raise ValueError(f"Unsupported ZIP compression in {entry.filename}")
        if zlib.crc32(data) != entry.CRC:
            raise ValueError(f"CRC check failed for {entry.filename}")
        return data


def write_bytes(destination, data):
    destination.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        tmp.replace(destination)
    finally:
        tmp.unlink(missing_ok=True)


def copy_legacy_masks(sample_id, legacy, folder, shadow_dir):
    for label in ("LANE", "POTHOLE", "SHADOW"):
        destination_dir = shadow_dir if label == "SHADOW" else folder
        label_path = destination_dir / f"{sample_id}_{label}.png"
        for suffix in ("", "_DRAFT"):
            filename = f"{sample_id}_{label}{suffix}.png"
            source = legacy / filename
            destination = destination_dir / filename
            if source.is_file() and not label_path.exists() and not destination.exists():
                write_bytes(destination, source.read_bytes())


PLACEHOLDER_TEXT = b"AnnotationStatus\0unlabeled"
PLACEHOLDER_CHUNK = (
    struct.pack(">I", len(PLACEHOLDER_TEXT))
    + b"tEXt" + PLACEHOLDER_TEXT
    + struct.pack(">I", zlib.crc32(b"tEXt" + PLACEHOLDER_TEXT))
)
PNG_HEADER_SIZE = 33  # PNG signature and IHDR chunk


def is_blank_placeholder(path):
    with path.open("rb") as stream:
        stream.seek(PNG_HEADER_SIZE)
        return stream.read(len(PLACEHOLDER_CHUNK)) == PLACEHOLDER_CHUNK


def prepare_blank_masks(destination, sample_id, raw, shadow_dir):
    pending = []
    for label in ("LANE", "POTHOLE", "SHADOW"):
        folder = shadow_dir if label == "SHADOW" else destination.parent
        label_path = folder / f"{sample_id}_{label}.png"
        draft = folder / f"{sample_id}_{label}_DRAFT.png"
        if not label_path.exists() or draft.is_file():
            pending.append((label_path, draft))
    if not pending:
        return
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Cannot decode {destination.name}")
    success, png = cv2.imencode(".png", np.zeros(image.shape[:2], dtype=np.uint8))
    if not success:
        raise ValueError(f"Cannot encode blank masks for {sample_id}")
    blank = png.tobytes()
    placeholder = blank[:PNG_HEADER_SIZE] + PLACEHOLDER_CHUNK + blank[PNG_HEADER_SIZE:]
    for label_path, draft in pending:
        if draft.is_file() and draft.read_bytes() != blank:
            continue  # Leave a draft the user may already have started editing.
        if not label_path.exists():
            write_bytes(label_path, placeholder)
        draft.unlink(missing_ok=True)


def collect_hrp4k(output, shadow_dir, local_archive=None, workers=4):
    pending = []
    for sample_id, (member, checksum) in HRP4K_SAMPLES.items():
        destination = output / sample_id / f"{sample_id}_RAW.jpg"
        legacy = LEGACY_SAMPLE_DIR / sample_id
        copy_legacy_masks(sample_id, legacy, destination.parent, shadow_dir)
        copy_legacy_masks(sample_id, destination.parent, destination.parent, shadow_dir)
        cached = HRP4K_CACHE_DIR / destination.name
        for source in (destination, legacy / destination.name, cached):
            if not source.is_file():
                continue
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != checksum:
                continue
            if source != destination:
                write_bytes(destination, data)
            prepare_blank_masks(destination, sample_id, data, shadow_dir)
            break
        else:
            pending.append((sample_id, member, checksum, destination))
    print(f"HRP4K: {len(HRP4K_SAMPLES) - len(pending)}/{len(HRP4K_SAMPLES)} images already verified.", flush=True)
    if not pending:
        return

    remote = None if local_archive else RangeArchive(HRP4K_ARCHIVE_URL)
    try:
        with zipfile.ZipFile(local_archive or remote) as archive, ThreadPoolExecutor(max_workers=workers) as pool:
            entries = [archive.getinfo(member) for _, member, _, _ in pending]
            offsets = sorted({item.header_offset for item in archive.infolist()})
            ends = dict(zip(offsets, offsets[1:] + [archive.start_dir]))

            def download(entry, sample_id, checksum, destination):
                if remote:
                    data = remote.compressed_member(entry, ends[entry.header_offset])
                else:
                    data = archive.read(entry)
                if hashlib.sha256(data).hexdigest() != checksum:
                    raise ValueError(f"SHA-256 mismatch for {entry.filename}")
                write_bytes(destination, data)
                prepare_blank_masks(destination, sample_id, data, shadow_dir)
                return destination.name

            jobs = [pool.submit(download, entry, sample_id, checksum, destination)
                    for entry, (sample_id, _, checksum, destination) in zip(entries, pending)]
            for i, job in enumerate(jobs, 1):
                print(f"[{i}/{len(jobs)}] {job.result()}", flush=True)
    finally:
        if remote:
            remote.close()


SOURCES = ("ird_dashcam", "hrp4k")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", nargs="+", default=SOURCES, choices=SOURCES)
    ap.add_argument("--archive", type=Path, help="Dùng ZIP HRP4K chính thức có sẵn trên máy")
    ap.add_argument("--workers", type=int, default=4, help="Số lượt tải HRP4K đồng thời")
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers phải lớn hơn 0")
    if args.archive and "hrp4k" not in args.sources:
        ap.error("--archive cần nguồn hrp4k")

    if "ird_dashcam" in args.sources:
        count = collect_ird_dashcam()
        if count != len(IRD_DASHCAM_SELECTED):
            raise SystemExit(f"IRD Dashcam: thiếu dữ liệu ({count}/{len(IRD_DASHCAM_SELECTED)} mẫu).")
        print(f"IRD Dashcam: {count} mẫu trong {rel(OUT_DIR)}/.")

    if "hrp4k" in args.sources:
        try:
            collect_hrp4k(OUT_DIR, SHADOW_DIR, args.archive, args.workers)
        except (OSError, RuntimeError, KeyError, ValueError, cv2.error, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
            raise SystemExit(f"HRP4K tải chưa xong: {exc}. Chạy lại để tiếp tục.") from exc
        print(f"HRP4K: ảnh gốc đã được xác minh tại {rel(OUT_DIR)}/<sample_id>/.")

    print("Chạy script 03 để tạo metadata, sau đó chạy script 04 để tính tầng từ mask đã gán.")


if __name__ == "__main__":
    main()
