"""R-3 — đo tỉ lệ pixel mép p và độ phồng σ_W / MAD dưới bóng THẬT (chỉ đo, không chỉnh tham số)."""
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.proposed import local_std

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / "robust_roughness" / "code"))
from run_robust import MAD_TO_SIGMA, WIN, edge_fraction, local_mad, residual  # noqa: E402  (cùng định nghĩa R-2)

MIN_SHADOW_PX = 2000
MIN_BLOB_PX = 50
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def shadow_samples():
    """Trả mọi mẫu (eval + extra) có bóng thật và mặt nạ SHADOW."""
    out = []
    for split in ("eval", "extra"):
        for s in RoadDataset(split=split):
            if s.shadow_ratio_percent > 0 and s.shadow_mask is not None:
                out.append((split, s))
    return out


def robust_sigma(x):
    """σ̂ = 1.4826 · median|x − median(x)|  (σ nền của ảnh)."""
    return MAD_TO_SIGMA * np.median(np.abs(x - np.median(x)))


def measure(s):
    """Một ảnh → dict: số mảnh bóng, p trong bóng, độ phồng σ_W và MAD (trong bóng / ngoài bóng)."""
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    g, road = residual(rgb, s.lane_mask)
    healthy = road & ~(s.pothole_mask > 0)
    shadow = s.shadow_mask > 0
    in_sh, out_sh = healthy & shadow, healthy & ~shadow
    n_cc, _, stats, _ = cv2.connectedComponentsWithStats((shadow & road).astype(np.uint8))
    row = {"sample_id": s.sample_id, "shadow_tier": s.shadow_tier, "shadow_pct": s.shadow_ratio_percent,
           "n_blobs": int((stats[1:, cv2.CC_STAT_AREA] >= MIN_BLOB_PX).sum()), "shadow_px": int(in_sh.sum())}
    if in_sh.sum() < MIN_SHADOW_PX or out_sh.sum() < MIN_SHADOW_PX:
        return row
    p = edge_fraction(g, healthy, robust_sigma(g[out_sh]))
    row["p_median"] = float(np.median(p[in_sh]))
    for name, feat in (("sigma_w", local_std(g, road, WIN)), ("mad", local_mad(g, road))):
        row[f"infl_{name}"] = float(np.median(feat[in_sh]) / max(np.median(feat[out_sh]), 1e-9))
    return row


def contact_sheet(samples, df, out_path, n=12):
    """Ảnh có p cao nhất, viền vàng = mặt nạ bóng, để xem bằng mắt cái gì làm p cao."""
    top = df.dropna(subset=["p_median"]).nlargest(n, "p_median")
    by_id = {s.sample_id: s for _, s in samples}
    cols = 4
    fig, axes = plt.subplots(int(np.ceil(len(top) / cols)), cols, figsize=(20, 3.6 * np.ceil(len(top) / cols)))
    for ax, (_, r) in zip(axes.ravel(), top.iterrows()):
        s = by_id[r.sample_id]
        img = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        cnts, _ = cv2.findContours((s.shadow_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        img = cv2.drawContours(img.copy(), cnts, -1, (255, 230, 0), 2)
        ax.imshow(img)
        ax.set_title(f"p={r.p_median:.3f}  σ_W×{r.infl_sigma_w:.2f}  MAD×{r.infl_mad:.2f}\n{r.sample_id[:34]}", fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    fig.savefig(out_path, dpi=90, bbox_inches="tight")


if __name__ == "__main__":
    samples = shadow_samples()
    df = pd.DataFrame([measure(s) for _, s in samples])
    df.insert(0, "split", [sp for sp, _ in samples])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DIR / "per_image.csv", index=False)
    pd.set_option("display.width", 200)
    print(df.sort_values("p_median", ascending=False).round(3).to_string(index=False))
    ok = df.dropna(subset=["p_median"])
    print(f"\nđo được {len(ok)}/{len(df)} ảnh;  p_median < 0.1: {(ok.p_median < 0.1).sum()};  p_median ≥ 0.15: {(ok.p_median >= 0.15).sum()}")
    contact_sheet(samples, df, OUT_DIR / "top_p.png")
