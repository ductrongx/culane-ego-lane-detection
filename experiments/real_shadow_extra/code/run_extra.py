"""H-X1 — chạy các biến thể P (tham số khoá từ H-M2) + B2 trên ảnh extra có mặt nạ bóng thật."""
import sys
from functools import partial
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "to_human"))
from make_gallery import make_overlay  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import BASELINES
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
METHODS = {
    "B2": BASELINES["B2_adaptive_local"],
    "log": partial(texture_segment, illum="log", win=31, fixed_thr=0.09),
    "hp2": partial(texture_segment, illum="homomorphic", sigma=2, gamma_l=0.0, gamma_h=1.0, win=31, fixed_thr=0.06),
    "med15": partial(texture_segment, illum="median", median_k=15, win=31, fixed_thr=0.08),
    "med31": partial(texture_segment, illum="median", median_k=31, win=31, fixed_thr=0.09),
}


def main() -> None:
    """Đánh giá theo tier, lưu CSV, vẽ lưới ảnh tier_2/3 (bóng thật) cho log vs med15."""
    ds = RoadDataset(split="extra", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    samples = [s for s in ds if s.shadow_mask is not None]
    per = evaluate_methods(samples, METHODS)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "extra_per_image.csv", index=False)
    per["group"] = np.where(per["tier"] == "tier_1", "tier_1", "tier_2+3")
    summ = summarize_by_group(per, group_cols=("method", "group"))
    summ.to_csv(OUT / "extra_summary.csv", index=False)
    for col in ["micro_f1", "micro_precision", "micro_recall", "micro_shadow_fp_rate"]:
        print(col); print(summ.pivot(index="method", columns="group", values=col).loc[list(METHODS)].round(3))
    print("\nF1 từng ảnh (tier_2+3):")
    print(per[per.group == "tier_2+3"].pivot(index=["sample_id", "tier"], columns="method", values="f1")[list(METHODS)].round(2))

    shadowed = [s for s in samples if s.shadow_tier != "tier_1"]
    fig, axs = plt.subplots(len(shadowed), 3, figsize=(10, 3.2 * len(shadowed)))
    for r, s in enumerate(shadowed):
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        lane, gt, sh = s.lane_mask > 0, s.pothole_mask > 0, s.shadow_mask > 0
        axs[r, 0].imshow(make_overlay(rgb, np.zeros_like(gt), gt, lane, sh)); axs[r, 0].set_title(f"{s.sample_id} {s.shadow_tier}\n(xanh dương = ổ gà thật, vàng = bóng)", fontsize=8)
        for c, m in [(1, "log"), (2, "med15")]:
            pred = METHODS[m](rgb, s.lane_mask)
            f1 = per[(per.sample_id == s.sample_id) & (per.method == m)]["f1"].iloc[0]
            axs[r, c].imshow(make_overlay(rgb, pred, gt, lane, sh)); axs[r, c].set_title(f"{m}  F1={f1:.2f}", fontsize=9)
        for a in axs[r]: a.axis("off")
    fig.tight_layout(); fig.savefig(ROOT / "to_human/figs/hx1_real_shadow.png", dpi=80)


if __name__ == "__main__":
    main()
