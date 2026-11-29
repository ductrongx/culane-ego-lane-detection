"""R-4 — F1 phân đoạn của P_row (σ_W) vs P_row_MAD (chỉ đổi phép đo độ nhám), B2 làm mốc; DEV tổng hợp + ảnh thật."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import adaptive_local
from pothole_shadow.baselines.baselines import _default_post, _finish, preprocess_gray
from pothole_shadow.evaluation import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import remove_illumination, row_relative, texture_segment

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / "synthetic_shadow" / "code"))
sys.path.insert(0, str(EXP / "robust_roughness" / "code"))
from run_synthetic import make_shadow, shade_sample  # noqa: E402  (cùng bóng và seed với S-1)
from run_robust import local_mad  # noqa: E402  (cùng MAD với R-2)

K = 0.4
OUT_DIR = Path(__file__).resolve().parents[1] / "results"
SUMMARY_COLS = ["n_images", "micro_precision", "micro_recall", "micro_f1", "micro_shadow_fp_road_pct"]


def p_row_mad(rgb, lane, median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05):
    """P_row với σ_W thay bằng σ̂_MAD: pixel ổ gà ⇔ σ̂/m(y) > rel_thr AND σ̂ > fixed_thr, rồi hậu xử lý chung."""
    _, blurred, road = preprocess_gray(rgb, lane, 3)
    g = remove_illumination(blurred, "median", median_k=median_k)
    rough = local_mad(g, road, win)
    raw = road & (row_relative(rough, road) > rel_thr) & (rough > fixed_thr)
    return _finish(raw, road, _default_post(7, 7, 300), False, {}, {})


METHODS = {
    "B2": lambda rgb, lane: adaptive_local(rgb, lane, block_size=75, offset=5),
    "P_row": lambda rgb, lane: texture_segment(rgb, lane, illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05),
    "P_row_MAD": p_row_mad,
}


def run_dev_synthetic():
    """DEV 99 ảnh: không bóng + soft/sharp/dapple ở k = K."""
    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]
    frames = []
    for cond in ["none", "soft", "sharp", "dapple"]:
        shaded = base if cond == "none" else [shade_sample(s, *make_shadow(s, i, cond), K) for i, s in enumerate(base)]
        df = evaluate_methods(shaded, METHODS)
        df["condition"] = cond
        frames.append(df)
        print(f"DEV {cond} xong", flush=True)
    return pd.concat(frames, ignore_index=True)


def run_real():
    """Ảnh thật: EVAL có ổ gà + extra, gắn nhãn nguồn để tách bảng."""
    frames = []
    for split in ("eval", "extra"):
        df = evaluate_methods(RoadDataset(split=split, only_potholes=True), METHODS)
        df["source_split"] = split
        frames.append(df)
        print(f"{split} xong", flush=True)
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    # tự kiểm: ảnh phẳng → không tô gì
    flat = np.full((200, 300, 3), 120, np.uint8)
    assert not p_row_mad(flat, np.full((200, 300), 255, np.uint8)).any()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 200)
    dev = run_dev_synthetic()
    dev.to_csv(OUT_DIR / "dev_per_image.csv", index=False)
    dev_sum = summarize_by_group(dev, ("condition", "method"))
    dev_sum.to_csv(OUT_DIR / "dev_summary.csv", index=False)
    print(dev_sum.set_index(["condition", "method"])[SUMMARY_COLS].round(3))

    real = run_real()
    real.to_csv(OUT_DIR / "real_per_image.csv", index=False)
    real_sum = summarize_by_group(real, ("source_split", "tier", "method"))
    real_sum.to_csv(OUT_DIR / "real_summary.csv", index=False)
    print(real_sum.set_index(["source_split", "tier", "method"])[SUMMARY_COLS].round(3))
