"""Vẽ hình cho báo cáo tiến độ to_human/ từ CSV kết quả thí nghiệm."""
import dataclasses
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "to_human" / "figs"
sys.path.insert(0, str(ROOT / "experiments" / "p_ablation" / "code"))
COLORS = {"B2_adaptive_local": "#9a9a9a", "B3_relative_median": "#c9a227", "P_none": "#d1495b",
          "P_log": "#2e86ab", "P_homo": "#1b4965", "P_homomorphic": "#1b4965"}


def plot_k_sweep() -> None:
    """F1 theo k (E4) cho mọi phương pháp."""
    s = pd.read_csv(ROOT / "experiments/p_ablation/results/e4_synthetic_summary.csv")
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for m, g in s.groupby("method"):
        g = g.sort_values("k")
        ax.plot(g["k"], g["micro_f1"], "o-", label=m, color=COLORS.get(m))
    ax.invert_xaxis(); ax.set_xlabel("k (hệ số chiếu sáng trong bóng — nhỏ = đậm)"); ax.set_ylabel("micro-F1")
    ax.set_title("E4: bóng nhân tạo đè lên ổ gà"); ax.legend(fontsize=7); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(FIG / "e4_k_sweep.png", dpi=130)


def plot_edge() -> None:
    """F1 theo độ mềm mép bóng (H1.1), k=0.4."""
    s = pd.read_csv(ROOT / "experiments/p_edge_mechanism/results/edge_test_summary.csv")
    order = ["edge0", "edge4", "edge16", "edge48", "uniform"]
    p = s.pivot(index="cond", columns="method", values="micro_f1").loc[order]
    ax = p.plot.bar(figsize=(6, 3.6), color=[COLORS[c] for c in p.columns], rot=0)
    ax.axhline(0.208, ls="--", c="k", lw=1, label="P_log không bóng")
    ax.set_xlabel("mép bóng: sắc → mềm → không mép (tối đều)"); ax.set_ylabel("micro-F1")
    ax.set_title("H1.1: thủ phạm là MÉP bóng (k=0.4)"); ax.legend(fontsize=7)
    plt.tight_layout(); plt.savefig(FIG / "h11_edge.png", dpi=130)


def plot_tradeoff() -> None:
    """Đánh đổi F1 không bóng vs F1 dưới bóng theo σ high-pass (H2)."""
    s = pd.read_csv(ROOT / "experiments/p_small_sigma_hp/results/h2_summary.csv")
    p = s.pivot(index="method", columns="cond", values="micro_f1")
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.plot(p["noshadow"], p["edge4"], "o", color="#2e86ab")
    for m, r in p.iterrows():
        ax.annotate(m, (r["noshadow"], r["edge4"]), xytext=(4, 4), textcoords="offset points", fontsize=8)
    lim = [0, 0.23]; ax.plot(lim, lim, ":", c="gray", label="bền hoàn toàn (y = x)")
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_xlabel("F1 không bóng"); ax.set_ylabel("F1 dưới bóng (k=.4, mép mềm 4px)")
    ax.set_title("H2: σ high-pass là núm đánh đổi"); ax.legend(fontsize=7); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(FIG / "h2_tradeoff.png", dpi=130)


def plot_example() -> None:
    """Một ảnh dev có bóng nhân tạo: σ_W của P_log vs P_hp2 và mặt nạ kết quả."""
    from run_e4_synthetic import shadow_over_pothole
    from pothole_shadow import RoadDataset
    from pothole_shadow.core import apply_shadow
    from pothole_shadow.proposed import texture_segment
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    i = 12; s = ds[i * 4]
    hard, soft = shadow_over_pothole(s, seed=2000 + i, edge_sigma=4.0)
    rgb = apply_shadow(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), soft, 0.4)
    a = texture_segment(rgb, s.lane_mask, illum="log", win=31, return_steps=True)
    b = texture_segment(rgb, s.lane_mask, illum="homomorphic", sigma=2, gamma_l=0, gamma_h=1, win=31, return_steps=True)
    panels = [("ảnh + bóng k=0.4", rgb), ("GT ổ gà", s.pothole_mask), ("σ_W  P_log", a.steps["sigma_w"]),
              ("mặt nạ P_log", a.mask), ("σ_W  P_hp2", b.steps["sigma_w"]), ("mặt nạ P_hp2", b.mask)]
    fig, axs = plt.subplots(2, 3, figsize=(11, 5))
    for ax, (t, im) in zip(axs.ravel(), panels):
        ax.imshow(im, cmap=None if im.ndim == 3 else "gray"); ax.set_title(t, fontsize=9); ax.axis("off")
    fig.tight_layout(); fig.savefig(FIG / "example_sigma_w.png", dpi=110)


if __name__ == "__main__":
    plot_k_sweep(); plot_edge(); plot_tradeoff(); plot_example(); print("figs ok")
