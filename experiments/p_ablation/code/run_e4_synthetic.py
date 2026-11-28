"""E4/E3 — bóng nhân tạo phủ LÊN ổ gà, quét k; so sánh P_none / P_log / P_homo với B2, B3."""
import dataclasses
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import BASELINES
from pothole_shadow.core import apply_shadow, synthetic_shadow
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
KS = [1.0, 0.8, 0.6, 0.4, 0.3, 0.2]
METHODS = {
    "B2_adaptive_local": BASELINES["B2_adaptive_local"],
    "B3_relative_median": BASELINES["B3_relative_median"],
    "P_none": partial(texture_segment, illum="none", win=31),
    "P_log": partial(texture_segment, illum="log", win=31),
    "P_homo": partial(texture_segment, illum="homomorphic", win=31),
}


def shadow_over_pothole(sample, seed: int, edge_sigma: float = 4.0):
    """Mặt nạ bóng = mảng tán cây ngẫu nhiên ∪ vùng ổ gà nới rộng 20 px → bóng chắc chắn đè ổ gà."""
    hard, _ = synthetic_shadow(sample.lane_mask, seed=seed, cover=0.30, blob_sigma=40.0, edge_sigma=0)
    pot = cv2.dilate((sample.pothole_mask > 0).astype(np.uint8), np.ones((41, 41), np.uint8)) > 0
    hard = (hard | pot) & (sample.lane_mask > 0)
    soft = cv2.GaussianBlur(hard.astype(np.float32), (0, 0), edge_sigma) if edge_sigma > 0 else hard.astype(np.float32)
    return hard, soft


def main() -> None:
    """Quét k trên ~100 ảnh dev tier_1, lưu bảng từng ảnh và bảng tổng hợp."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    masks = [shadow_over_pothole(s, seed=2000 + i) for i, s in enumerate(base)]
    frames = []
    for k in KS:
        shaded = []
        for s, (hard, soft) in zip(base, masks):
            rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
            bgr = cv2.cvtColor(apply_shadow(rgb, soft, k), cv2.COLOR_RGB2BGR)
            shaded.append(dataclasses.replace(s, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8), shadow_tier=f"k={k}"))
        df = evaluate_methods(shaded, METHODS)
        df["k"] = k
        frames.append(df)
        print(f"k={k} done", flush=True)
    per = pd.concat(frames, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "e4_synthetic_per_image.csv", index=False)
    summ = summarize_by_group(per, group_cols=("method", "k"))
    summ.to_csv(OUT / "e4_synthetic_summary.csv", index=False)
    pd.set_option("display.width", 250)
    print(summ.pivot(index="k", columns="method", values="micro_f1").sort_index(ascending=False).round(3))
    print(summ.pivot(index="k", columns="method", values="micro_recall").sort_index(ascending=False).round(3))
    print(summ.pivot(index="k", columns="method", values="micro_shadow_fp_rate").sort_index(ascending=False).round(3))


if __name__ == "__main__":
    main()
