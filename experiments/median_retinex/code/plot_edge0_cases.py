"""Vẽ 2 ca: (1) med31 gãy ở viền sắc (ảnh idx 57), (2) med15 'tốt lên' khi có viền sắc (idx 44)."""
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_median import make_shadow  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.core import apply_shadow
from pothole_shadow.proposed import local_std, median_retinex, texture_segment

ROOT = Path(__file__).resolve().parents[3]


def overlay(rgb, pred, gt, lane, hard):
    """TP xanh lá, FP đỏ, FN xanh dương; viền bóng màu vàng."""
    out = rgb.copy()
    for (p, g), c in {(True, True): (0, 200, 0), (True, False): (230, 30, 30), (False, True): (30, 90, 255)}.items():
        m = (pred == p) & (gt == g) & lane
        out[m] = (0.45 * out[m] + 0.55 * np.array(c)).astype(np.uint8)
    cnts, _ = cv2.findContours(hard.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(out, cnts, -1, (255, 220, 0), 2)
    return out


def main() -> None:
    """Mỗi hàng: ảnh+bóng | phần dư median | σ_W | kết quả; 2 ca × 2 điều kiện."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    cases = [(57, 31, "edge4"), (57, 31, "edge0"), (44, 15, "noshadow"), (44, 15, "edge0")]
    fig, axs = plt.subplots(4, 4, figsize=(16, 10.5))
    for r, (idx, km, cond) in enumerate(cases):
        s = ds[idx * 4]
        k, hard, soft = make_shadow(s, idx, cond)
        rgb = apply_shadow(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), soft, k)
        lane, gt = s.lane_mask > 0, s.pothole_mask > 0
        g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (3, 3), 0)
        res = median_retinex(g, km)
        sw = local_std(res, lane, 31)
        pred = texture_segment(rgb, s.lane_mask, illum="median", median_k=km, win=31)
        tp, fp, fn = (pred & gt & lane).sum(), (pred & ~gt & lane).sum(), (~pred & gt & lane).sum()
        f1 = 2 * tp / max(2 * tp + fp + fn, 1)
        panels = [(rgb, None, f"[{idx}] med{km}, {cond}"), (np.where(lane, res, 0), "coolwarm", "phần dư ln I − median"),
                  (np.where(lane, sw, 0), "magma", "σ_W"), (overlay(rgb, pred, gt, lane, hard), None, f"kết quả F1={f1:.2f}")]
        for c, (im, cmap, t) in enumerate(panels):
            kw = {"vmin": -0.5, "vmax": 0.5} if cmap == "coolwarm" else ({"vmin": 0, "vmax": 0.25} if cmap == "magma" else {})
            axs[r, c].imshow(im, cmap=cmap, **kw); axs[r, c].set_title(t, fontsize=9); axs[r, c].axis("off")
    fig.tight_layout()
    fig.savefig(ROOT / "to_human/figs/hm1_edge0_cases.png", dpi=95)


if __name__ == "__main__":
    main()
