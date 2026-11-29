"""S-1 — chạy empty / B2 / P_row trên 99 ảnh DEV phủ bóng nhân tạo (3 loại × 5 mức k); lưu bảng và hình."""
import dataclasses
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import adaptive_local
from pothole_shadow.core import apply_shadow, synthetic_shadow
from pothole_shadow.evaluation import evaluate, evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

KS = [1.0, 0.8, 0.6, 0.4, 0.2]
SHADOW_TYPES = ["soft", "sharp", "dapple"]
OUT_DIR = Path(__file__).resolve().parents[1] / "results"
METHODS = {
    "empty": lambda rgb, lane: np.zeros(lane.shape[:2], bool),
    "B2": lambda rgb, lane: adaptive_local(rgb, lane, block_size=75, offset=5),
    "P_row": lambda rgb, lane: texture_segment(rgb, lane, illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05),
}


def shadow_over_pothole(sample, seed, edge_sigma):
    """Mặt nạ bóng = mảng tán cây ngẫu nhiên ∪ vùng ổ gà nới rộng 20 px (bóng chắc chắn đè ổ gà); chép từ nhánh research."""
    hard, _ = synthetic_shadow(sample.lane_mask, seed=seed, cover=0.30, blob_sigma=40.0, edge_sigma=0)
    pot = cv2.dilate((sample.pothole_mask > 0).astype(np.uint8), np.ones((41, 41), np.uint8)) > 0
    hard = (hard | pot) & (sample.lane_mask > 0)
    soft = cv2.GaussianBlur(hard.astype(np.float32), (0, 0), edge_sigma) if edge_sigma > 0 else hard.astype(np.float32)
    return hard, soft


def make_shadow(sample, i, shadow_type):
    """Trả (hard, soft) của loại bóng `shadow_type` cho ảnh thứ i; seed cố định để tái lập."""
    if shadow_type == "dapple":
        return synthetic_shadow(sample.lane_mask, seed=3000 + i, cover=0.4, blob_sigma=8.0, edge_sigma=1.0)
    return shadow_over_pothole(sample, seed=2000 + i, edge_sigma={"soft": 4.0, "sharp": 0.0}[shadow_type])


def shade_sample(sample, hard, soft, k):
    """Trả bản sao sample với ảnh đã phủ bóng hệ số k và shadow_mask = vùng bóng (để đo tô nhầm trong bóng)."""
    rgb = cv2.cvtColor(sample.image_bgr, cv2.COLOR_BGR2RGB)
    bgr = cv2.cvtColor(apply_shadow(rgb, soft, k), cv2.COLOR_RGB2BGR)
    return dataclasses.replace(sample, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8))


def run_all(base):
    """Chạy mọi (loại bóng, k, phương pháp); trả bảng từng ảnh."""
    frames = []
    for shadow_type in SHADOW_TYPES:
        masks = [make_shadow(s, i, shadow_type) for i, s in enumerate(base)]
        for k in KS:
            shaded = [shade_sample(s, hard, soft, k) for s, (hard, soft) in zip(base, masks)]
            df = evaluate_methods(shaded, METHODS)
            df["shadow_type"], df["k"] = shadow_type, k
            frames.append(df)
            print(f"{shadow_type} k={k} xong", flush=True)
    return pd.concat(frames, ignore_index=True)


def add_f1_retention(summary):
    """Thêm cột f1_keep = F1(k) / F1(k = 1) cho từng (phương pháp, loại bóng): 1 = không bị bóng ảnh hưởng."""
    base = summary[summary.k == 1.0].set_index(["method", "shadow_type"])["micro_f1"]
    summary["f1_keep"] = [f1 / base.get((m, t), np.nan) if base.get((m, t), 0) > 0 else np.nan
                          for m, t, f1 in zip(summary.method, summary.shadow_type, summary.micro_f1)]
    return summary


def plot_curves(summary, out_path):
    """Lưới 3 hàng (loại bóng) × 4 cột (F1, độ giữ F1, % tô nhầm trong bóng, sai số % hư hỏng) theo k."""
    cols = [("micro_f1", "F1 ↑"), ("f1_keep", "Độ giữ F1 = F1(k)/F1(1) ↑"),
            ("micro_shadow_fp_road_pct", "% mặt đường tô nhầm trong bóng ↓"), ("macro_damage_abs_err", "Sai số % hư hỏng ↓")]
    style = {"empty": dict(color="black", ls=":"), "B2": dict(color="#7f7f7f"), "P_row": dict(color="#1f77b4", lw=2.5)}
    fig, axes = plt.subplots(len(SHADOW_TYPES), len(cols), figsize=(18, 10), sharex=True)
    for r, shadow_type in enumerate(SHADOW_TYPES):
        for c, (metric, title) in enumerate(cols):
            ax = axes[r, c]
            for name in METHODS:
                if name == "empty" and metric in ("micro_f1", "f1_keep", "micro_shadow_fp_road_pct"):
                    continue
                g = summary[(summary.method == name) & (summary.shadow_type == shadow_type)].sort_values("k")
                ax.plot(g.k, g[metric], marker="o", label=name, **style[name])
            ax.invert_xaxis()
            ax.grid(alpha=0.3)
            if r == 0:
                ax.set_title(title)
            if c == 0:
                ax.set_ylabel(f"bóng {shadow_type}")
            if r == len(SHADOW_TYPES) - 1:
                ax.set_xlabel("k (1 = không bóng → 0.2 = bóng rất đậm)")
    axes[0, 3].legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)


def overlay(rgb, pred, gt, lane, hard):
    """Xanh lá = TP, đỏ = FP, vàng = FN; viền xanh dương = mép bóng."""
    out = (rgb * 0.6).astype(np.uint8)
    gt, lane = gt > 0, lane > 0
    out[pred & gt] = (0, 220, 0)
    out[pred & ~gt & lane] = (230, 0, 0)
    out[~pred & gt] = (255, 210, 0)
    cnts, _ = cv2.findContours(hard.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cnts, -1, (0, 120, 255), 2)
    return out


def plot_gallery(base, i, out_path, k=0.4):
    """Một ảnh, 3 loại bóng ở mức k: ảnh có bóng | B2 | P_row."""
    s = base[i]
    fig, axes = plt.subplots(len(SHADOW_TYPES), 3, figsize=(13, 3 * len(SHADOW_TYPES)))
    for r, shadow_type in enumerate(SHADOW_TYPES):
        hard, soft = make_shadow(s, i, shadow_type)
        shaded = shade_sample(s, hard, soft, k)
        rgb = cv2.cvtColor(shaded.image_bgr, cv2.COLOR_BGR2RGB)
        axes[r, 0].imshow(rgb)
        axes[r, 0].set_title(f"bóng {shadow_type}, k={k}", fontsize=9)
        for c, name in enumerate(["B2", "P_row"], start=1):
            pred = METHODS[name](rgb, s.lane_mask)
            m = evaluate(pred, s.pothole_mask, s.lane_mask, shadow_mask=hard)
            axes[r, c].imshow(overlay(rgb, pred, s.pothole_mask, s.lane_mask, hard))
            axes[r, c].set_title(f"{name}  P={m['precision']:.2f} R={m['recall']:.2f} F1={m['f1']:.2f}", fontsize=9)
    for ax in axes.ravel():
        ax.axis("off")
    fig.suptitle("Xanh lá = tô đúng · Đỏ = tô nhầm · Vàng = bỏ sót · Viền xanh dương = mép bóng", fontsize=10)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)


if __name__ == "__main__":
    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    per = run_all(base)
    per.to_csv(OUT_DIR / "per_image.csv", index=False)
    summary = add_f1_retention(summarize_by_group(per, ("method", "shadow_type", "k")))
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    pd.set_option("display.width", 250)
    for metric in ["micro_f1", "f1_keep", "micro_precision", "micro_recall", "micro_shadow_fp_road_pct", "macro_damage_abs_err"]:
        print(f"\n== {metric}")
        print(summary.pivot_table(index="k", columns=["shadow_type", "method"], values=metric).sort_index(ascending=False).round(3))
    plot_curves(summary, OUT_DIR / "fig_curves.png")
    p_row_1 = per[(per.method == "P_row") & (per.shadow_type == "soft") & (per.k == 1.0)].reset_index(drop=True)
    plot_gallery(base, int(p_row_1.loc[p_row_1.f1.idxmax(), "idx"]), OUT_DIR / "fig_gallery.png")
