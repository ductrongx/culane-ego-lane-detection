from pathlib import Path
import cv2
import numpy as np
import pandas as pd
from pothole_shadow import estimate_shadow_mask, stratify_shadow_sample

WORKSPACE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
SHADOW_MASKS_DIR = DATA_DIR / "shadow_masks"
PREVIEW_DIR = DATA_DIR / "eval_stratified_preview"

def create_preview_overlay(raw_bgr, lane_mask, pothole_mask, shadow_mask, info_text):
    """Tạo ảnh overlay trực quan: viền đỏ là bóng, viền xanh lá là ổ gà."""
    preview = raw_bgr.copy()
    
    # Tô màu đỏ bán trong suốt cho vùng bóng
    shadow_colored = np.zeros_like(preview)
    shadow_colored[shadow_mask > 0] = [0, 0, 255] # Đỏ (BGR)
    preview = cv2.addWeighted(preview, 1.0, shadow_colored, 0.35, 0)
    
    # Viền xanh lá cho ổ gà
    pothole_contours, _ = cv2.findContours((pothole_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(preview, pothole_contours, -1, (0, 255, 0), 2)
    
    # Viền vàng cho làn đường
    lane_contours, _ = cv2.findContours((lane_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(preview, lane_contours, -1, (0, 255, 255), 1)

    # Viết text thông tin lên góc trên
    cv2.rectangle(preview, (10, 10), (600, 50), (0, 0, 0), -1)
    cv2.putText(preview, info_text, (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return preview

def main():
    if not METADATA_CSV.exists():
        print(f"[!] Không tìm thấy file: {METADATA_CSV}")
        return

    df = pd.read_csv(METADATA_CSV)
    print(f"[*] Đọc thành công {len(df)} dòng từ {METADATA_CSV}")

    # Lọc 171 ảnh eval có ổ gà
    eval_pothole_mask = (df["split"] == "eval") & (df["has_pothole"] == True)
    eval_indices = df[eval_pothole_mask].index
    print(f"[*] Tìm thấy {len(eval_indices)} ảnh có ổ gà trong tập EVAL cần phân tầng")

    # Tạo thư mục lưu trữ
    SHADOW_MASKS_DIR.mkdir(parents=True, exist_ok=True)
    for tier in ["tier_1", "tier_2", "tier_3"]:
        (PREVIEW_DIR / tier).mkdir(parents=True, exist_ok=True)

    # Khởi tạo các cột mới nếu chưa có
    if "shadow_ratio_percent" not in df.columns:
        df["shadow_ratio_percent"] = 0.0
    if "shadow_overlaps_pothole" not in df.columns:
        df["shadow_overlaps_pothole"] = False
    if "shadow_tier" not in df.columns:
        df["shadow_tier"] = ""
    if "shadow_rel_path" not in df.columns:
        df["shadow_rel_path"] = ""

    preview_counts = {"tier_1": 0, "tier_2": 0, "tier_3": 0}
    max_previews_per_tier = 5

    for count, idx in enumerate(eval_indices, 1):
        row = df.loc[idx]
        sample_id = row["sample_id"]
        raw_path = WORKSPACE_DIR / row["raw_rel_path"]
        lane_path = WORKSPACE_DIR / row["lane_rel_path"]
        pothole_path = WORKSPACE_DIR / row["pothole_rel_path"]

        img_bgr = cv2.imread(str(raw_path))
        lane_mask = cv2.imread(str(lane_path), cv2.IMREAD_GRAYSCALE)
        pothole_mask = cv2.imread(str(pothole_path), cv2.IMREAD_GRAYSCALE)

        if img_bgr is None or lane_mask is None or pothole_mask is None:
            continue

        # 1. Gọi thuật toán ước lượng bóng từ src/pothole_shadow
        shadow_mask = estimate_shadow_mask(img_bgr, lane_mask)

        # 2. Phân tầng theo quy chuẩn 2 yếu tố
        strat_res = stratify_shadow_sample(shadow_mask, lane_mask, pothole_mask)
        tier = strat_res["shadow_tier"]
        shadow_ratio = float(strat_res["shadow_ratio_percent"])
        has_overlap = bool(strat_res["shadow_overlaps_pothole"])

        # 3. Lưu mặt nạ bóng ra data/shadow_masks/
        shadow_filename = f"{sample_id}_SHADOW.png"
        shadow_dest = SHADOW_MASKS_DIR / shadow_filename
        cv2.imwrite(str(shadow_dest), shadow_mask)

        # 4. Cập nhật thông tin vào DataFrame
        df.at[idx, "shadow_ratio_percent"] = shadow_ratio
        df.at[idx, "shadow_overlaps_pothole"] = has_overlap
        df.at[idx, "shadow_tier"] = tier
        df.at[idx, "shadow_rel_path"] = f"data/shadow_masks/{shadow_filename}"

        # 5. Lưu ảnh preview đại diện cho từng tầng
        if preview_counts[tier] < max_previews_per_tier:
            info_str = f"[{tier.upper()}] Shadow: {shadow_ratio:.1f}% | Overlap: {has_overlap}"
            preview_img = create_preview_overlay(img_bgr, lane_mask, pothole_mask, shadow_mask, info_str)
            preview_path = PREVIEW_DIR / tier / f"{sample_id}_preview.jpg"
            cv2.imwrite(str(preview_path), preview_img)
            preview_counts[tier] += 1

        if count % 30 == 0 or count == len(eval_indices):
            print(f"    -> Đã xử lý {count}/{len(eval_indices)} ảnh eval...")

    # Lưu lại file metadata.csv đã cập nhật
    df.to_csv(METADATA_CSV, index=False, encoding="utf-8")
    print(f"\n[+] Đã cập nhật xong file: {METADATA_CSV}")
    print(f"[+] Đã lưu toàn bộ mặt nạ bóng tại: {SHADOW_MASKS_DIR}")
    print(f"[+] Đã lưu ảnh xem trước (preview) tại: {PREVIEW_DIR}")

    # Báo cáo thống kê phân tầng
    print("\n--- KẾT QUẢ PHÂN TẦNG EVAL (171 ẢNH CÓ Ổ GÀ) ---")
    eval_potholes = df[df["split"] == "eval"][df["has_pothole"] == True]
    tier_summary = eval_potholes.groupby("shadow_tier").agg(
        num_images=("sample_id", "count"),
        avg_shadow_ratio=("shadow_ratio_percent", "mean"),
        overlap_count=("shadow_overlaps_pothole", lambda x: (x == True).sum())
    )
    tier_summary["avg_shadow_ratio"] = tier_summary["avg_shadow_ratio"].round(1)
    print(tier_summary.to_string())

if __name__ == "__main__":
    main()
