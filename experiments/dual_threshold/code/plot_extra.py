"""Vẽ 8 ảnh extra có bóng thật: med15 ngưỡng cố định vs ngưỡng kép (tham số khoá từ TUNE)."""
import sys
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
from pothole_shadow.proposed import texture_segment

CFG = {"cố định σ_W>.08": {"fixed_thr": 0.08}, "kép r>2 & σ_W>.05": {"rel_thr": 2.0, "fixed_thr": 0.05}}

ex = [s for s in RoadDataset(split="extra", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
      if s.shadow_mask is not None and s.shadow_tier != "tier_1"]
fig, axs = plt.subplots(len(ex), 2, figsize=(7, 3.3 * len(ex)))
for r, s in enumerate(ex):
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    lane, gt, sh = s.lane_mask > 0, s.pothole_mask > 0, s.shadow_mask > 0
    for c, (name, kw) in enumerate(CFG.items()):
        p = texture_segment(rgb, s.lane_mask, illum="median", median_k=15, win=31, **kw)
        tp, fp, fn = (p & gt & lane).sum(), (p & ~gt & lane).sum(), (~p & gt & lane).sum()
        axs[r, c].imshow(make_overlay(rgb, p, gt, lane, sh))
        axs[r, c].set_title(f"{s.sample_id[4:]} · {name}\nF1={2*tp/max(2*tp+fp+fn,1):.2f}", fontsize=8); axs[r, c].axis("off")
fig.tight_layout(); fig.savefig(ROOT / "to_human/figs/hd1_extra_dual.png", dpi=80)
