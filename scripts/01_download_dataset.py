import os
import sys
import zipfile
import urllib.request
import time
from pathlib import Path

# Cấu hình đường dẫn
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
DATASET_DIR = RAW_DIR / "Dataset"
ZIP_PATH = RAW_DIR / "dataset_repo.zip"

GITHUB_ZIP_URL = "https://github.com/biankatpas/Cracks-and-Potholes-in-Road-Images-Dataset/archive/refs/heads/master.zip"
EXPECTED_SAMPLE_COUNT = 2235
EXPECTED_SUFFIXES = ["_RAW.jpg", "_LANE.png", "_POTHOLE.png", "_CRACK.png"]

def download_with_progress(url: str, dest_path: Path):
    """Tải file có hiển thị tiến trình và % hoàn thành."""
    print(f"[*] Đang tải dataset từ: {url}")
    print(f"[*] Lưu tạm tại: {dest_path}")
    
    start_time = time.time()
    
    def report_hook(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            percent = downloaded * 100 / total_size
            speed = downloaded / (time.time() - start_time + 1e-6) / (1024 * 1024)
            mb_downloaded = downloaded / (1024 * 1024)
            mb_total = total_size / (1024 * 1024)
            sys.stdout.write(f"\r    -> Đã tải: {mb_downloaded:.1f}/{mb_total:.1f} MB ({percent:.1f}%) - Tốc độ: {speed:.2f} MB/s")
        else:
            mb_downloaded = downloaded / (1024 * 1024)
            sys.stdout.write(f"\r    -> Đã tải: {mb_downloaded:.1f} MB (đang nhận dữ liệu...)")
        sys.stdout.flush()

    headers = {"User-Agent": "Mozilla/5.0"}
    req = urllib.request.Request(url, headers=headers)
    
    with urllib.request.urlopen(req) as response, open(dest_path, "wb") as out_file:
        total_size = int(response.headers.get("Content-Length", 0))
        block_size = 1024 * 64  # 64 KB
        block_num = 0
        while True:
            chunk = response.read(block_size)
            if not chunk:
                break
            out_file.write(chunk)
            block_num += 1
            report_hook(block_num, block_size, total_size)
            
    print(f"\n[+] Tải hoàn tất trong {time.time() - start_time:.1f} giây.")

def extract_dataset(zip_path: Path, target_dir: Path):
    """Giải nén thư mục Dataset/ từ zip vào data/raw/Dataset/."""
    print(f"[*] Đang giải nén {zip_path.name} vào {target_dir}...")
    target_dir.mkdir(parents=True, exist_ok=True)
    
    with zipfile.ZipFile(zip_path, "r") as zf:
        members = zf.namelist()
        # Tìm tiền tố thư mục Dataset bên trong file zip (thường là Cracks-and-Potholes-in-Road-Images-Dataset-master/Dataset/)
        dataset_prefix = None
        for m in members:
            if m.endswith("/Dataset/") or m == "Dataset/":
                dataset_prefix = m
                break
            elif "/Dataset/" in m:
                dataset_prefix = m[:m.find("/Dataset/") + len("/Dataset/")]
                break
                
        if not dataset_prefix:
            # Fallback nếu không có cấu trúc thư mục lồng
            dataset_prefix = "Dataset/"
            
        print(f"    Prefix tìm thấy trong zip: '{dataset_prefix}'")
        
        extracted_files = 0
        for member in members:
            if member.startswith(dataset_prefix) and not member.endswith("/"):
                # Lấy đường dẫn tương đối tính từ sau Dataset/
                relative_subpath = member[len(dataset_prefix):]
                dest_file = target_dir / relative_subpath
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(dest_file, "wb") as dst:
                    dst.write(src.read())
                extracted_files += 1
                if extracted_files % 1000 == 0:
                    print(f"    Đã giải nén {extracted_files} files...")
                    
    print(f"[+] Giải nén thành công {extracted_files} files vào {target_dir}")

def verify_dataset(target_dir: Path):
    """Kiểm tra đủ 2235 mẫu ảnh × 4 file (RAW, LANE, POTHOLE, CRACK)."""
    print(f"\n[*] Đang kiểm tra tính toàn vẹn dữ liệu tại: {target_dir}")
    if not target_dir.exists():
        print(f"[!] Lỗi: Thư mục {target_dir} không tồn tại!")
        return False
        
    sample_dirs = [
        d for d in target_dir.iterdir()
        if d.is_dir() and not d.name.startswith(("EXT_IRD_", "HRP"))
    ]
    print(f"    Tổng số thư mục mẫu tìm thấy: {len(sample_dirs)} (Yêu cầu: {EXPECTED_SAMPLE_COUNT})")
    
    missing_samples = []
    incomplete_samples = []
    
    for s_dir in sample_dirs:
        sample_id = s_dir.name
        # Kiểm tra đủ 4 file
        missing_files = []
        for suffix in EXPECTED_SUFFIXES:
            expected_file = s_dir / f"{sample_id}{suffix}"
            if not expected_file.exists():
                missing_files.append(suffix)
        if missing_files:
            incomplete_samples.append((sample_id, missing_files))
            
    print("\n" + "=" * 50)
    print("KẾT QUẢ KIỂM TRA (DATA INTEGRITY REPORT):")
    print(f" - Tổng số mẫu: {len(sample_dirs)} / {EXPECTED_SAMPLE_COUNT}")
    print(f" - Số mẫu thiếu file: {len(incomplete_samples)}")
    
    if len(sample_dirs) == EXPECTED_SAMPLE_COUNT and len(incomplete_samples) == 0:
        total_files = len(sample_dirs) * 4
        print(f"[V] CHÍNH XÁC: Đã có đủ {EXPECTED_SAMPLE_COUNT} mẫu × 4 files = {total_files} files!")
        print("=" * 50)
        return True
    else:
        print("[X] CHƯA ĐẠT: Dữ liệu chưa đủ hoặc bị lỗi!")
        if incomplete_samples:
            print("Một số mẫu bị thiếu file:", incomplete_samples[:5])
        print("=" * 50)
        return False

def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    
    # Bước 1: Kiểm tra xem dataset đã giải nén đủ chưa
    if DATASET_DIR.exists() and verify_dataset(DATASET_DIR):
        print("\n[+] Dataset đã sẵn sàng và đầy đủ, không cần tải lại.")
        return

    # Bước 2: Tải file zip nếu chưa có
    if not ZIP_PATH.exists():
        try:
            download_with_progress(GITHUB_ZIP_URL, ZIP_PATH)
        except Exception as e:
            print(f"\n[!] Lỗi khi tải dataset: {e}")
            if ZIP_PATH.exists():
                ZIP_PATH.unlink()
            sys.exit(1)
    else:
        print(f"[*] Đã tìm thấy file zip có sẵn: {ZIP_PATH} ({ZIP_PATH.stat().st_size / (1024*1024):.1f} MB)")

    # Bước 3: Giải nén
    try:
        extract_dataset(ZIP_PATH, DATASET_DIR)
    except Exception as e:
        print(f"[!] Lỗi khi giải nén: {e}")
        sys.exit(1)

    # Bước 4: Kiểm tra tính toàn vẹn
    success = verify_dataset(DATASET_DIR)
    if success:
        # Xóa file zip tạm để tiết kiệm dung lượng ổ cứng
        print(f"[*] Dọn dẹp: Đang xóa file zip tạm {ZIP_PATH.name}...")
        try:
            ZIP_PATH.unlink()
            print("[+] Đã xóa file zip tạm, giữ lại thư mục Dataset sạch đẹp.")
        except Exception as e:
            print(f"[!] Lưu ý: Không thể xóa file zip ({e})")
        print("\n[DONE] Hoàn tất chuẩn bị dữ liệu thô tại data/raw/Dataset/!")
    else:
        print("\n[!] Dữ liệu giải nén chưa khớp, vui lòng kiểm tra lại.")

if __name__ == "__main__":
    main()
