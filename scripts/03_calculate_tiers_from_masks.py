from pathlib import Path
import cv2
import numpy as np
import pandas as pd

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
SHADOW_MASKS_DIR = DATA_DIR / "shadow_masks"

ANNOTATED_SPLITS = ("eval", "extra")  # extra: mẫu bổ sung từ scripts/04_collect_additional_shadow_samples.py


def shadow_mask_path(row) -> Path:
    """Mẫu DNIT gốc: data/shadow_masks/<id>_SHADOW.png.
    Mẫu bổ sung (split='extra'): cùng thư mục ảnh RAW, data/additional_shadow_samples/<id>/<id>_SHADOW.png."""
    sid = row["sample_id"]
    if str(row.get("split", "")) == "extra":
        return (WORKSPACE_DIR / row["raw_rel_path"]).parent / f"{sid}_SHADOW.png"
    return SHADOW_MASKS_DIR / f"{sid}_SHADOW.png"


def update_stratification():
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not METADATA_CSV.exists():
        print(f"[!] Không tìm thấy: {METADATA_CSV}")
        return

    df = pd.read_csv(METADATA_CSV)
    eval_pothole_mask = (df["split"].isin(ANNOTATED_SPLITS)) & (df["has_pothole"] == True)
    eval_indices = df[eval_pothole_mask].index

    print(f"[*] Bắt đầu tính toán phân tầng cho {len(eval_indices)} ảnh (eval + extra) dựa trên mặt nạ bóng đã gán...")

    # Khởi tạo cột
    if "shadow_ratio_percent" not in df.columns:
        df["shadow_ratio_percent"] = 0.0
    if "shadow_overlaps_pothole" not in df.columns:
        df["shadow_overlaps_pothole"] = False
    if "shadow_tier" not in df.columns:
        df["shadow_tier"] = "tier_1"
    if "shadow_rel_path" not in df.columns:
        df["shadow_rel_path"] = ""

    count_t1 = 0
    count_t2 = 0
    count_t3 = 0

    for idx in eval_indices:
        row = df.loc[idx]
        sid = row["sample_id"]

        lane_path = WORKSPACE_DIR / row["lane_rel_path"]
        pothole_path = WORKSPACE_DIR / row["pothole_rel_path"]
        shadow_path = shadow_mask_path(row)
        shadow_rel = shadow_path.relative_to(WORKSPACE_DIR).as_posix()

        lane_mask = cv2.imread(str(lane_path), cv2.IMREAD_GRAYSCALE)
        pothole_mask = cv2.imread(str(pothole_path), cv2.IMREAD_GRAYSCALE)
        if lane_mask is not None and str(row["split"]) == "extra":
            # cập nhật lại số pixel mặt đường (LANE của mẫu bổ sung có thể đã được sửa tay)
            df.at[idx, "lane_pixels"] = int(np.count_nonzero(lane_mask > 0))

        road_pixels = np.count_nonzero(lane_mask > 0) if lane_mask is not None else 0

        # Kiểm tra file mặt nạ bóng đã vẽ
        has_shadow_file = shadow_path.exists()
        shadow_mask = None
        shadow_pixels = 0

        if has_shadow_file:
            shadow_mask = cv2.imread(str(shadow_path), cv2.IMREAD_GRAYSCALE)
            if shadow_mask is not None:
                # Đảm bảo kích thước shadow_mask khớp với lane_mask/pothole_mask nếu có lệch (do độ phân giải dataset)
                if lane_mask is not None and shadow_mask.shape != lane_mask.shape:
                    shadow_mask = cv2.resize(shadow_mask, (lane_mask.shape[1], lane_mask.shape[0]), interpolation=cv2.INTER_NEAREST)
                
                # Chỉ tính vùng bóng NẰM TRONG MẶT ĐƯỜNG (LANE)
                shadow_in_road = (shadow_mask > 0) & (lane_mask > 0) if lane_mask is not None else (shadow_mask > 0)
                shadow_pixels = int(np.count_nonzero(shadow_in_road))

        if road_pixels > 0 and shadow_pixels > 0:
            shadow_ratio = (shadow_pixels / road_pixels) * 100.0
            
            # Kiểm tra giao cắt với ổ gà (dilated 5px để bắt chạm viền)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            dilated_pothole = cv2.dilate((pothole_mask > 0).astype(np.uint8), kernel)
            overlap_pixels = np.count_nonzero((shadow_mask > 0) & (dilated_pothole > 0))
            has_overlap = bool(overlap_pixels > 0)

            # Quy tắc phân tầng theo Mục 3.5 TOPIC.md:
            if shadow_ratio < 5.0:
                tier = "tier_1"
                count_t1 += 1
            elif shadow_ratio <= 30.0 and not has_overlap:
                tier = "tier_2"
                count_t2 += 1
            else:
                tier = "tier_3"
                count_t3 += 1

            df.at[idx, "shadow_ratio_percent"] = round(shadow_ratio, 2)
            df.at[idx, "shadow_overlaps_pothole"] = has_overlap
            df.at[idx, "shadow_tier"] = tier
            df.at[idx, "shadow_rel_path"] = shadow_rel
        else:
            # Không có bóng hoặc tỉ lệ = 0% -> Tier 1
            df.at[idx, "shadow_ratio_percent"] = 0.0
            df.at[idx, "shadow_overlaps_pothole"] = False
            df.at[idx, "shadow_tier"] = "tier_1"
            df.at[idx, "shadow_rel_path"] = shadow_rel if has_shadow_file else ""
            count_t1 += 1

    df.to_csv(METADATA_CSV, index=False, encoding="utf-8")
    print(f"\n[+] Cập nhật thành công {METADATA_CSV}!")
    print("\n--- BÁO CÁO PHÂN TẦNG HIỆN TẠI (EVAL + EXTRA) ---")
    print(f"  • Tier 1 (Nhẹ / Không bóng): {count_t1} ảnh")
    print(f"  • Tier 2 (Vừa, ổ gà ngoài sáng): {count_t2} ảnh")
    print(f"  • Tier 3 (Nặng / bóng đè ổ gà): {count_t3} ảnh")
    sub = df.loc[eval_indices]
    print("\n  Chi tiết theo split:")
    print(sub.groupby("split")["shadow_tier"].value_counts().unstack(fill_value=0).to_string())

if __name__ == "__main__":
    update_stratification()
