from importlib import import_module
from pathlib import Path
import cv2
import numpy as np
import pandas as pd

metadata = import_module("03_prepare_metadata")

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
SHADOW_MASKS_DIR = DATA_DIR / "shadow_masks"
SUPPLEMENTAL_DIR = DATA_DIR / "additional_shadow_samples"

ANNOTATED_SPLITS = ("eval", "extra")  # extra: mẫu bổ sung từ scripts/02_collect_additional_shadow_samples.py


def shadow_mask_path(row) -> Path:
    """Ưu tiên mask bóng dùng chung; hỗ trợ metadata của bộ IRD cũ."""
    sid = row["sample_id"]
    shared = SHADOW_MASKS_DIR / f"{sid}_SHADOW.png"
    if not shared.is_file() and str(row.get("split", "")) == "extra":
        legacy = (WORKSPACE_DIR / row["raw_rel_path"]).parent / shared.name
        if legacy.is_file():
            return legacy
    return shared


def update_stratification():
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not METADATA_CSV.exists():
        print(f"[!] Không tìm thấy: {METADATA_CSV}")
        return

    df = pd.read_csv(METADATA_CSV)
    supplemental = metadata.build_metadata(None, SUPPLEMENTAL_DIR)
    known_sources = (metadata.IRD_SOURCE, metadata.HRP4K_SOURCE)
    old_supplemental = df["source"].isin(known_sources) if "source" in df.columns else pd.Series(False, index=df.index)
    if not supplemental.empty:
        old_supplemental |= df["sample_id"].isin(supplemental["sample_id"])
    df = pd.concat([df.loc[~old_supplemental], supplemental], ignore_index=True)
    pending = df["split"].eq("pending").sum()
    print(f"[*] {pending} mẫu bổ sung đang chờ gán nhãn.")
    eval_pothole_mask = df["split"].isin(ANNOTATED_SPLITS) & df["has_pothole"].eq(True) & df["has_lane"].eq(True)
    eval_indices = df[eval_pothole_mask].index

    print(f"[*] Bắt đầu tính toán phân tầng cho {len(eval_indices)} ảnh (eval + extra) dựa trên mặt nạ bóng đã gán...")

    # Khởi tạo cột
    if "shadow_ratio_percent" in df.columns:
        df["shadow_ratio_percent"] = df["shadow_ratio_percent"].astype(float)
    else:
        df["shadow_ratio_percent"] = 0.0
    if "shadow_overlaps_pothole" in df.columns:
        df["shadow_overlaps_pothole"] = df["shadow_overlaps_pothole"].astype("boolean")
    else:
        df["shadow_overlaps_pothole"] = False
    for column in ("shadow_tier", "shadow_rel_path"):
        df[column] = df[column].fillna("").astype(str) if column in df.columns else ""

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

        # Mẫu IRD chưa có nhãn bóng vẫn được giữ trong metadata.
        has_shadow_file = shadow_path.is_file()
        shadow_mask = cv2.imread(str(shadow_path), cv2.IMREAD_GRAYSCALE) if has_shadow_file else None
        if row["split"] == "extra" and (
            shadow_mask is None
            or (not shadow_mask.any() and metadata.collector.is_blank_placeholder(shadow_path))
        ):
            df.at[idx, "shadow_ratio_percent"] = 0.0
            df.at[idx, "shadow_overlaps_pothole"] = False
            df.at[idx, "shadow_tier"] = ""
            df.at[idx, "shadow_rel_path"] = ""
            continue

        shadow_pixels = 0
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
            overlap_pixels = np.count_nonzero(shadow_in_road & (dilated_pothole > 0))
            has_overlap = bool(overlap_pixels > 0)

            # Quy tắc phân tầng theo Mục 3.5 TOPIC.md:
            if has_overlap or shadow_ratio > 30.0:
                tier = "tier_3"
                count_t3 += 1
            elif shadow_ratio < 5.0:
                tier = "tier_1"
                count_t1 += 1
            else:
                tier = "tier_2"
                count_t2 += 1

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
    sub = df.loc[eval_indices].dropna(subset=["shadow_tier"])
    sub = sub[sub["shadow_tier"].ne("")]
    print("\n  Chi tiết theo split:")
    print(sub.groupby("split")["shadow_tier"].value_counts().unstack(fill_value=0).to_string())

if __name__ == "__main__":
    update_stratification()
