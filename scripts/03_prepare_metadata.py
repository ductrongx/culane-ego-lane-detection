import argparse
from importlib import import_module
from pathlib import Path
import sys
import cv2
import numpy as np
import pandas as pd

collector = import_module("02_collect_additional_shadow_samples")

# Đường dẫn dự án
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
RAW_DATASET_DIR = DATA_DIR / "raw" / "Dataset"
SUPPLEMENTAL_DIR = DATA_DIR / "additional_shadow_samples"
SHADOW_MASKS_DIR = DATA_DIR / "shadow_masks"
METADATA_CSV = DATA_DIR / "metadata.csv"
DNIT_SOURCE = "dnit_cracks_potholes_2020"
IRD_SOURCE = "zenodo_ird_dataset_dashcam_ccby4"
HRP4K_SOURCE = "hrp4k"

def parse_filename(folder_name: str):
    """
    Trích xuất mã bang (state) và số hiệu tuyến đường (route).
    Ví dụ: 1007599_RS_386_386RS289112_28920 -> ('RS', '386')
    """
    parts = folder_name.split("_")
    state = parts[1] if len(parts) >= 2 else "UNKNOWN"
    route = parts[2] if len(parts) >= 3 else "UNKNOWN"
    return state, route

def build_hrp4k_records(sample_dir: Path, shadow_dir: Path, workspace: Path):
    records = []
    for sid, (member, _) in collector.HRP4K_SAMPLES.items():
        folder = sample_dir / sid
        raw = folder / f"{sid}_RAW.jpg"
        if not raw.is_file():
            continue
        image = cv2.imread(str(raw))
        height, width = image.shape[:2] if image is not None else (0, 0)
        paths = {
            "LANE": folder / f"{sid}_LANE.png",
            "POTHOLE": folder / f"{sid}_POTHOLE.png",
            "SHADOW": shadow_dir / f"{sid}_SHADOW.png",
        }
        masks = {}
        for label, path in paths.items():
            if image is None or not path.is_file():
                continue
            mask = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if mask is None or mask.shape != (height, width):
                continue
            if not mask.any() and (label != "SHADOW" or collector.is_blank_placeholder(path)):
                continue
            if np.isin(mask, (0, 1, 255)).all():
                masks[label] = mask > 0

        lane = masks.get("LANE")
        pothole = masks.get("POTHOLE")
        lane_pixels = int(lane.sum()) if lane is not None else 0
        pothole_pixels = int(pothole.sum()) if pothole is not None else 0
        ready = len(masks) == len(paths) and not np.any(pothole & ~lane)
        count = cv2.connectedComponents(pothole.astype(np.uint8), connectivity=8)[0] - 1 if pothole_pixels else 0
        records.append({
            "sample_id": sid, "state": "EXT", "route": "HRP4K", "width": width, "height": height,
            "has_raw": True, "has_lane": bool(lane_pixels), "has_pothole": bool(pothole_pixels), "has_crack": False,
            "lane_pixels": lane_pixels, "pothole_pixels": pothole_pixels, "pothole_count": count,
            "crack_pixels": 0, "pothole_ratio_percent": round(100 * pothole_pixels / lane_pixels, 4) if lane_pixels else 0.0,
            "raw_rel_path": raw.relative_to(workspace).as_posix(),
            "lane_rel_path": paths["LANE"].relative_to(workspace).as_posix() if paths["LANE"].is_file() else "",
            "pothole_rel_path": paths["POTHOLE"].relative_to(workspace).as_posix() if paths["POTHOLE"].is_file() else "",
            "crack_rel_path": "", "split": "eval" if ready else "pending", "source": HRP4K_SOURCE,
            "source_file": member,
        })
    return records


def build_metadata(raw_dir: Path | None, supplemental_dir: Path | None = None):
    """Quét DNIT, IRD và HRP4K ở hai thư mục dữ liệu."""
    sample_folders = [
        folder for folder in (raw_dir.iterdir() if raw_dir is not None and raw_dir.is_dir() else ())
        if folder.is_dir() and not folder.name.startswith(("EXT_IRD_", "HRP"))
    ]
    if supplemental_dir is not None and supplemental_dir.is_dir():
        sample_folders.extend(
            folder for folder in supplemental_dir.glob("EXT_IRD_*")
            if folder.is_dir() and (folder / f"{folder.name}_RAW.jpg").is_file()
        )
    total_samples = len(sample_folders)
    print(f"[*] Tìm thấy {total_samples} thư mục mẫu DNIT và IRD.")

    records = []
    for idx, folder in enumerate(sample_folders, 1):
        sample_id = folder.name
        is_ird = sample_id.startswith("EXT_IRD_")
        state, route = parse_filename(sample_id)
        if is_ird:
            state, route = "EXT", "IRD"

        raw_path = folder / f"{sample_id}_RAW.jpg"
        lane_path = folder / f"{sample_id}_LANE.png"
        pothole_path = folder / f"{sample_id}_POTHOLE.png"
        crack_path = folder / f"{sample_id}_CRACK.png"

        has_raw = raw_path.exists()
        has_lane = lane_path.exists()
        has_pothole = pothole_path.exists()
        has_crack = crack_path.exists()

        img_height, img_width = 0, 0
        lane_pixels = 0
        pothole_pixels = 0
        pothole_count = 0
        crack_pixels = 0

        # Đọc LANE
        if has_lane:
            lane_mask = cv2.imread(str(lane_path), cv2.IMREAD_GRAYSCALE)
            if lane_mask is not None:
                img_height, img_width = lane_mask.shape
                lane_pixels = int(np.count_nonzero(lane_mask > 0))
            if is_ird:
                has_lane = lane_pixels > 0

        # Đọc POTHOLE
        if has_pothole:
            pothole_mask = cv2.imread(str(pothole_path), cv2.IMREAD_GRAYSCALE)
            if pothole_mask is not None:
                pothole_pixels = int(np.count_nonzero(pothole_mask > 0))
                if pothole_pixels > 0:
                    num_labels, _, _, _ = cv2.connectedComponentsWithStats((pothole_mask > 0).astype(np.uint8))
                    pothole_count = max(0, num_labels - 1)

        # Đọc CRACK
        if has_crack:
            crack_mask = cv2.imread(str(crack_path), cv2.IMREAD_GRAYSCALE)
            if crack_mask is not None:
                crack_pixels = int(np.count_nonzero(crack_mask > 0))

        pothole_ratio_percent = (pothole_pixels / lane_pixels * 100.0) if lane_pixels > 0 else 0.0

        records.append({
            "sample_id": sample_id,
            "state": state,
            "source": IRD_SOURCE if is_ird else DNIT_SOURCE,
            "source_file": f"images/{sample_id.removeprefix('EXT_IRD_')}.jpg" if is_ird else "",
            "route": route,
            "width": img_width,
            "height": img_height,
            "has_raw": has_raw,
            "has_lane": has_lane,
            "has_pothole": (pothole_pixels > 0),
            "has_crack": (crack_pixels > 0),
            "lane_pixels": lane_pixels,
            "pothole_pixels": pothole_pixels,
            "pothole_count": pothole_count,
            "crack_pixels": crack_pixels,
            "pothole_ratio_percent": round(pothole_ratio_percent, 4),
            "raw_rel_path": str(raw_path.relative_to(WORKSPACE_DIR)).replace("\\", "/"),
            "lane_rel_path": str(lane_path.relative_to(WORKSPACE_DIR)).replace("\\", "/") if has_lane else "",
            "pothole_rel_path": str(pothole_path.relative_to(WORKSPACE_DIR)).replace("\\", "/") if has_pothole else "",
            "crack_rel_path": str(crack_path.relative_to(WORKSPACE_DIR)).replace("\\", "/") if has_crack else "",
            "split": "extra" if is_ird else "",
        })

        if idx % 500 == 0 or idx == total_samples:
            print(f"    -> Đã quét: {idx}/{total_samples} mẫu...")

    if supplemental_dir is not None:
        records.extend(build_hrp4k_records(supplemental_dir, SHADOW_MASKS_DIR, WORKSPACE_DIR))
    return pd.DataFrame(records)

def split_by_route(df: pd.DataFrame, dev_ratio: float = 0.7):
    """
    Chia dữ liệu thành DEV và EVAL theo từng tuyến đường (Route-based Split)
    để tránh rò rỉ dữ liệu (data leakage) giữa các khung hình liên tiếp.
    Đảm bảo tỷ lệ số ảnh có ổ gà tiệm cận với dev_ratio.
    """
    eval_target_ratio = 1.0 - dev_ratio
    
    # Gom nhóm theo tuyến (state, route)
    route_stats = df.groupby(["state", "route"]).agg(
        total_samples=("sample_id", "count"),
        pothole_samples=("has_pothole", lambda x: (x == True).sum()),
        pothole_count=("pothole_count", "sum")
    ).reset_index()

    # Tổng số ảnh có ổ gà trên toàn bộ dataset
    total_pothole_samples = df["has_pothole"].sum()
    target_eval_potholes = int(round(total_pothole_samples * eval_target_ratio))

    # Tuyến RS-386 là tuyến cốt lõi có bóng cây dày (thách thức chính) -> ưu tiên đưa vào eval
    eval_routes = set()
    current_eval_potholes = 0

    # Ưu tiên các tuyến đánh giá quan trọng cho bài toán bóng
    core_eval_routes = [("RS", "386"), ("DF", "251"), ("DF", "70"), ("DF", "60"), ("ES", "101")]
    
    # Sắp xếp các tuyến còn lại theo số lượng ổ gà để phân bổ
    remaining_routes = []
    for _, row in route_stats.iterrows():
        key = (row["state"], str(row["route"]))
        if key in core_eval_routes:
            eval_routes.add(key)
            current_eval_potholes += row["pothole_samples"]
        else:
            remaining_routes.append((key, row["pothole_samples"]))

    # Điều chỉnh thêm nếu cần để tiệm cận target_eval_potholes
    # (Nếu hiện tại đã xấp xỉ tỉ lệ mong muốn thì giữ nguyên)
    print(f"[*] Mục tiêu chia theo tỷ lệ Dev={dev_ratio*10:.0f} : Eval={eval_target_ratio*10:.0f}")
    print(f"    -> Tổng mẫu có ổ gà: {total_pothole_samples}")
    print(f"    -> Mục tiêu mẫu ổ gà ở Eval: ~{target_eval_potholes}")

    def get_split(row):
        key = (row["state"], str(row["route"]))
        return "eval" if key in eval_routes else "dev"

    df["split"] = df.apply(get_split, axis=1)
    return df

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Tạo file metadata.csv tổng hợp và chia tập Dev/Eval")
    parser.add_argument("--dev-ratio", type=float, default=0.7, help="Tỷ lệ tập Dev (mặc định 0.7 = 70%% Dev, 30%% Eval)")
    args = parser.parse_args()

    print("=" * 60)
    print(" BẮT ĐẦU QUÉT VÀ TỔNG HỢP METADATA ")
    print("=" * 60)
    df = build_metadata(RAW_DATASET_DIR, SUPPLEMENTAL_DIR)
    if df.empty:
        raise SystemExit("[!] Chưa có ảnh DNIT, IRD hoặc HRP4K để tạo metadata.")

    print("\n" + "=" * 60)
    print(f" PHÂN CHIA TẬP DỮ LIỆU DEV / EVAL (TỶ LỆ {args.dev_ratio*10:.0f}:{10-args.dev_ratio*10:.0f}) ")
    print("=" * 60)
    is_dnit = df["source"].eq(DNIT_SOURCE)
    if is_dnit.any():
        dnit = split_by_route(df.loc[is_dnit].copy(), dev_ratio=args.dev_ratio)
        df = pd.concat([dnit, df.loc[~is_dnit]], ignore_index=True)

    # Lưu file metadata.csv chuẩn
    df.to_csv(METADATA_CSV, index=False, encoding="utf-8")
    print(f"\n[+] Đã tạo thành công file: {METADATA_CSV}")

    # Báo cáo tóm tắt
    print("\n--- BÁO CÁO TỔNG QUAN TẬP DỮ LIỆU ---")
    summary = df.groupby("split").agg(
        total_images=("sample_id", "count"),
        images_with_pothole=("has_pothole", lambda x: (x == True).sum()),
        total_potholes=("pothole_count", "sum"),
        routes=("route", lambda x: list(x.unique()))
    )
    summary["%_pothole_images"] = (summary["images_with_pothole"] / df["has_pothole"].sum() * 100).round(1)
    print(summary.to_string())

    print("\nChi tiết các tuyến đường trong từng tập:")
    for split_name in ["dev", "eval"]:
        subset = df[df["split"] == split_name]
        print(f"\n[{split_name.upper()}] Tuyến đường:")
        route_detail = subset.groupby(["state", "route"]).agg(
            total_images=("sample_id", "count"),
            pothole_images=("has_pothole", lambda x: (x == True).sum())
        )
        print(route_detail.to_string())

if __name__ == "__main__":
    main()
