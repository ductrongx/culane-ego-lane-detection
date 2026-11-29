"""R-1 — so sánh hai cách đo độ nhám (σ_W, √λ_min) dưới 4 điều kiện bóng bằng chỉ số không cần ngưỡng."""
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

from pothole_shadow import RoadDataset
from pothole_shadow.baselines.baselines import preprocess_gray
from pothole_shadow.proposed import local_std, remove_illumination, row_relative

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "synthetic_shadow" / "code"))
from run_synthetic import make_shadow, shade_sample  # noqa: E402  (cùng bóng và seed với S-1)

WIN = 31
K = 0.4
CONDITIONS = ["none", "soft", "sharp", "dapple"]
MEASURES = ["sigma_w", "sqrt_lambda_min"]
MAX_PX = 3000                       # số pixel tối đa mỗi lớp mỗi ảnh khi tính AUC (lấy mẫu ngẫu nhiên, seed cố định)
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def masked_box_mean(x, valid, win):
    """Trung bình trong ô win×win chỉ trên pixel hợp lệ:  box(x·M) / box(M)."""
    v = valid.astype(np.float32)
    n = cv2.boxFilter(v, -1, (win, win))
    return cv2.boxFilter(x.astype(np.float32) * v, -1, (win, win)) / np.maximum(n, 1e-6)


def sqrt_lambda_min(g, valid, win, sigma_d=1.0):
    """
    √λ_min của tensor cấu trúc:  J = box_win([g_x², g_x g_y; g_x g_y, g_y²]),
    λ_min = (J_xx + J_yy)/2 − sqrt(((J_xx − J_yy)/2)² + J_xy²).
    Mép thẳng: gradient một hướng → λ_min ≈ 0; kết cấu lởm chởm: gradient mọi hướng → λ_min lớn.
    """
    gs = cv2.GaussianBlur(g.astype(np.float32), (0, 0), sigma_d)
    gx = cv2.Sobel(gs, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(gs, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    jxx, jxy, jyy = (masked_box_mean(p, valid, win) for p in (gx * gx, gx * gy, gy * gy))
    lam_min = (jxx + jyy) / 2 - np.sqrt(((jxx - jyy) / 2) ** 2 + jxy ** 2)
    return np.sqrt(np.maximum(lam_min, 0.0))


def roughness_maps(rgb, lane_mask):
    """Trả (dict tên cách đo → bản đồ đặc trưng, mặt nạ mặt đường); cùng đầu vào g như P_row."""
    _, blurred, road = preprocess_gray(rgb, lane_mask, 3)
    g = remove_illumination(blurred, "median", median_k=15)
    return {"sigma_w": local_std(g, road, WIN), "sqrt_lambda_min": sqrt_lambda_min(g, road, WIN)}, road


def sample_pixels(values, mask, rng):
    """Lấy tối đa MAX_PX giá trị trong mask (ngẫu nhiên, không lặp)."""
    v = values[mask]
    return v if v.size <= MAX_PX else rng.choice(v, MAX_PX, replace=False)


def auc(pos, neg):
    """AUC = P(giá trị ổ gà > giá trị đường lành) = U / (n_pos · n_neg) (Mann–Whitney)."""
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    return mannwhitneyu(pos, neg).statistic / (len(pos) * len(neg))


def collect(base):
    """Duyệt ảnh × điều kiện; trả (bảng độ phồng nền theo ảnh, dict mẫu pixel cho AUC)."""
    rng = np.random.default_rng(0)
    rows, pools = [], {(m, c, kind): [] for m in MEASURES for c in CONDITIONS for kind in ("pot", "road", "road_in_shadow")}
    for i, s in enumerate(base):
        pot = s.pothole_mask > 0
        baseline_median = {}
        for cond in CONDITIONS:
            if cond == "none":
                rgb, hard = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), np.zeros(pot.shape, bool)
            else:
                hard, soft = make_shadow(s, i, cond)
                rgb = cv2.cvtColor(shade_sample(s, hard, soft, K).image_bgr, cv2.COLOR_BGR2RGB)
            maps, road = roughness_maps(rgb, s.lane_mask)
            healthy = road & ~pot
            for m, feat in maps.items():
                med = float(np.median(feat[healthy]))
                baseline_median.setdefault(m, med)
                rows.append({"idx": i, "condition": cond, "measure": m, "inflation": med / max(baseline_median[m], 1e-9)})
                rel = row_relative(feat, road)
                pools[(m, cond, "pot")].append(sample_pixels(rel, pot & road, rng))
                pools[(m, cond, "road")].append(sample_pixels(rel, healthy, rng))
                pools[(m, cond, "road_in_shadow")].append(sample_pixels(rel, healthy & hard, rng))
    return pd.DataFrame(rows), pools


def summarize(per, pools):
    """Bảng (cách đo × điều kiện): độ phồng nền (trung vị theo ảnh), AUC, AUC so với đường trong bóng."""
    out = []
    for m in MEASURES:
        for c in CONDITIONS:
            pos = np.concatenate(pools[(m, c, "pot")])
            out.append({"measure": m, "condition": c,
                        "inflation": per[(per.measure == m) & (per.condition == c)].inflation.median(),
                        "auc": auc(pos, np.concatenate(pools[(m, c, "road")])),
                        "auc_vs_shadow_road": auc(pos, np.concatenate(pools[(m, c, "road_in_shadow")]))})
    return pd.DataFrame(out)


def plot_maps(s, i, out_path):
    """Một ảnh dưới bóng dapple và sharp: ảnh | σ_W / m(y) | √λ_min / m(y), cùng thang màu 0..4."""
    fig, axes = plt.subplots(2, 3, figsize=(15, 6.4))
    for r, cond in enumerate(["sharp", "dapple"]):
        hard, soft = make_shadow(s, i, cond)
        rgb = cv2.cvtColor(shade_sample(s, hard, soft, K).image_bgr, cv2.COLOR_BGR2RGB)
        maps, road = roughness_maps(rgb, s.lane_mask)
        axes[r, 0].imshow(rgb)
        axes[r, 0].set_title(f"bóng {cond}, k={K}")
        for c, m in enumerate(MEASURES, start=1):
            rel = np.where(road, row_relative(maps[m], road), np.nan)
            im = axes[r, c].imshow(rel, cmap="magma", vmin=0, vmax=4)
            cnts, _ = cv2.findContours((s.pothole_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in cnts:
                axes[r, c].plot(cnt[:, 0, 0], cnt[:, 0, 1], color="cyan", lw=1.5)
            axes[r, c].set_title(f"{m} / trung vị hàng  (viền xanh = ổ gà thật)")
    for ax in axes.ravel():
        ax.axis("off")
    fig.colorbar(im, ax=axes[:, 1:], fraction=0.02, label="nhám gấp mấy lần hàng (ngưỡng P_row = 2)")
    fig.savefig(out_path, dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    # tự kiểm: mép thẳng → √λ_min ≈ 0 còn σ_W lớn; nhiễu ngẫu nhiên → cả hai lớn
    step = np.zeros((101, 101), np.float32)
    step[:, 50:] = np.log(0.4)
    noise = np.random.default_rng(0).normal(0, 0.1, (101, 101)).astype(np.float32)
    full = np.ones((101, 101), bool)
    assert sqrt_lambda_min(step, full, WIN)[50, 50] < 0.01 < local_std(step, full, WIN)[50, 50]
    assert sqrt_lambda_min(noise, full, WIN)[50, 50] > 0.01

    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]
    per, pools = collect(base)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT_DIR / "inflation_per_image.csv", index=False)
    summary = summarize(per, pools)
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    pd.set_option("display.width", 200)
    for col in ["inflation", "auc", "auc_vs_shadow_road"]:
        print(f"\n== {col}")
        print(summary.pivot(index="measure", columns="condition", values=col)[CONDITIONS].round(3))
    plot_maps(base[40], 40, OUT_DIR / "fig_maps.png")
