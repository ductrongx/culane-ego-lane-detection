"""R-2 — so sánh độ nhám σ_W (P_row) với MAD (thống kê bền) dưới 4 điều kiện bóng; đo thêm tỉ lệ pixel mép p."""
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from pothole_shadow import RoadDataset
from pothole_shadow.baselines.baselines import preprocess_gray
from pothole_shadow.proposed import local_std, remove_illumination, row_relative

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / "synthetic_shadow" / "code"))
sys.path.insert(0, str(EXP / "roughness_measure" / "code"))
from run_synthetic import make_shadow, shade_sample  # noqa: E402  (cùng bóng và seed với S-1, R-1)
from run_measures import auc, masked_box_mean, sample_pixels  # noqa: E402  (cùng chỉ số với R-1)

WIN = 31
STRIDE = 4
K = 0.4
CONDITIONS = ["none", "soft", "sharp", "dapple"]
MEASURES = ["sigma_w", "mad"]
MAD_TO_SIGMA = 1.4826               # 1/Φ⁻¹(0.75): σ̂ = 1.4826·MAD bằng σ khi dữ liệu Gauss
EDGE_Z = 3.0                        # pixel "mép" = |g| > 3σ₀
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def local_mad(g, valid, win=WIN, stride=STRIDE):
    """
    Độ nhám bền trong ô win×win, chỉ trên pixel hợp lệ:
        σ̂ = 1.4826 · median_W | g − median_W(g) |
    shortcut: tính trên lưới bước `stride` rồi nội suy tuyến tính; đổi stride=1 nếu cần bản đồ chính xác từng pixel.
    """
    H, W = g.shape
    r = win // 2
    x = np.where(valid, g, np.nan).astype(np.float32)
    x = np.pad(x, r, constant_values=np.nan)
    windows = sliding_window_view(x, (win, win))[::stride, ::stride]   # (h, w, win, win), chỉ là view
    out = np.empty(windows.shape[:2], np.float32)
    for i in range(windows.shape[0]):                                   # từng hàng lưới để giữ bộ nhớ nhỏ
        rowwin = windows[i].reshape(windows.shape[1], -1)
        med = np.nanmedian(rowwin, axis=1, keepdims=True)
        out[i] = MAD_TO_SIGMA * np.nanmedian(np.abs(rowwin - med), axis=1)
    out = np.nan_to_num(out, nan=0.0)                                   # ô không có pixel mặt đường
    return cv2.resize(out, (W, H), interpolation=cv2.INTER_LINEAR)[:H, :W] if stride > 1 else out


def residual(rgb, lane_mask):
    """Trả (g = ln I − median₁₅(ln I), mặt nạ mặt đường) — cùng đầu vào với P_row."""
    _, blurred, road = preprocess_gray(rgb, lane_mask, 3)
    return remove_illumination(blurred, "median", median_k=15), road


def edge_fraction(g, healthy, sigma0):
    """p(x,y) = tỉ lệ pixel đường lành trong ô win×win có |g| > EDGE_Z·σ₀ (pixel 'mép')."""
    return masked_box_mean((np.abs(g) > EDGE_Z * sigma0).astype(np.float32), healthy, WIN)


def shaded_rgb(s, i, cond):
    """Trả (ảnh RGB dưới điều kiện bóng `cond`, mặt nạ bóng cứng)."""
    if cond == "none":
        return cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), np.zeros(s.pothole_mask.shape, bool)
    hard, soft = make_shadow(s, i, cond)
    return cv2.cvtColor(shade_sample(s, hard, soft, K).image_bgr, cv2.COLOR_BGR2RGB), hard


def collect(base):
    """Duyệt ảnh × điều kiện; trả (bảng độ phồng + p theo ảnh, dict mẫu pixel cho AUC)."""
    rng = np.random.default_rng(0)
    rows, pools = [], {(m, c, k): [] for m in MEASURES for c in CONDITIONS for k in ("pot", "road", "road_in_shadow")}
    for i, s in enumerate(base):
        pot = s.pothole_mask > 0
        base_med, sigma0 = {}, None
        for cond in CONDITIONS:
            rgb, hard = shaded_rgb(s, i, cond)
            g, road = residual(rgb, s.lane_mask)
            healthy = road & ~pot
            if sigma0 is None:                                          # cond == "none" chạy đầu tiên
                gh = g[healthy]
                sigma0 = MAD_TO_SIGMA * np.median(np.abs(gh - np.median(gh)))
            p = edge_fraction(g, healthy, sigma0)
            p_zone = healthy & hard if cond != "none" else healthy
            p_vals = p[p_zone] if p_zone.any() else np.array([np.nan])
            maps = {"sigma_w": local_std(g, road, WIN), "mad": local_mad(g, road)}
            for m, feat in maps.items():
                med = float(np.median(feat[healthy]))
                base_med.setdefault(m, med)
                rows.append({"idx": i, "condition": cond, "measure": m,
                             "inflation": med / max(base_med[m], 1e-9),
                             "p_median": float(np.median(p_vals)), "p_over_half": float(np.mean(p_vals > 0.5))})
                rel = row_relative(feat, road)
                pools[(m, cond, "pot")].append(sample_pixels(rel, pot & road, rng))
                pools[(m, cond, "road")].append(sample_pixels(rel, healthy, rng))
                pools[(m, cond, "road_in_shadow")].append(sample_pixels(rel, healthy & hard, rng))
        print(f"\r{i + 1}/{len(base)}", end="", flush=True)
    print()
    return pd.DataFrame(rows), pools


def summarize(per, pools):
    """Bảng (cách đo × điều kiện): độ phồng nền, AUC, AUC trong bóng, p (trung vị theo ảnh)."""
    out = []
    for m in MEASURES:
        for c in CONDITIONS:
            sel = per[(per.measure == m) & (per.condition == c)]
            pos = np.concatenate(pools[(m, c, "pot")])
            out.append({"measure": m, "condition": c, "inflation": sel.inflation.median(),
                        "auc": auc(pos, np.concatenate(pools[(m, c, "road")])),
                        "auc_vs_shadow_road": auc(pos, np.concatenate(pools[(m, c, "road_in_shadow")])),
                        "p_median": sel.p_median.median(), "p_over_half": sel.p_over_half.median()})
    return pd.DataFrame(out)


def plot_maps(s, i, out_path):
    """Ảnh dưới bóng sharp/dapple: ảnh | σ_W / m(y) | MAD / m(y) | p, viền xanh = ổ gà thật."""
    fig, axes = plt.subplots(2, 4, figsize=(20, 6.4))
    cnts, _ = cv2.findContours((s.pothole_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    g0, road0 = residual(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), s.lane_mask)
    gh = g0[road0 & ~(s.pothole_mask > 0)]
    sigma0 = MAD_TO_SIGMA * np.median(np.abs(gh - np.median(gh)))
    for r, cond in enumerate(["sharp", "dapple"]):
        rgb, _ = shaded_rgb(s, i, cond)
        g, road = residual(rgb, s.lane_mask)
        axes[r, 0].imshow(rgb)
        axes[r, 0].set_title(f"bóng {cond}, k={K}")
        for c, (name, feat) in enumerate([("sigma_w", local_std(g, road, WIN)), ("mad", local_mad(g, road))], start=1):
            im = axes[r, c].imshow(np.where(road, row_relative(feat, road), np.nan), cmap="magma", vmin=0, vmax=4)
            axes[r, c].set_title(f"{name} / trung vị hàng")
        pm = axes[r, 3].imshow(np.where(road, edge_fraction(g, road & ~(s.pothole_mask > 0), sigma0), np.nan),
                               cmap="viridis", vmin=0, vmax=1)
        axes[r, 3].set_title("p = tỉ lệ pixel mép trong ô")
        for c in (1, 2, 3):
            for cnt in cnts:
                axes[r, c].plot(cnt[:, 0, 0], cnt[:, 0, 1], color="cyan", lw=1.5)
    for ax in axes.ravel():
        ax.axis("off")
    fig.colorbar(im, ax=axes[:, 1:3], fraction=0.02, label="nhám gấp mấy lần hàng (ngưỡng P_row = 2)")
    fig.colorbar(pm, ax=axes[:, 3], fraction=0.04, label="p (MAD gãy khi > 0.5)")
    fig.savefig(out_path, dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    # tự kiểm: MAD bỏ qua 10% pixel cực lớn còn σ phồng; ô thuần Gauss → MAD ≈ σ
    rng = np.random.default_rng(0)
    full = np.ones((61, 61), bool)
    noise = rng.normal(0, 0.03, (61, 61)).astype(np.float32)
    spiky = noise.copy()
    spiky[rng.random(spiky.shape) < 0.1] = 0.4
    assert abs(local_mad(noise, full, stride=1)[30, 30] / 0.03 - 1) < 0.15
    assert local_mad(spiky, full, stride=1)[30, 30] < 1.5 * 0.03 < 3 * 0.03 < local_std(spiky, full, WIN)[30, 30]

    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]
    per, pools = collect(base)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT_DIR / "per_image.csv", index=False)
    summary = summarize(per, pools)
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    pd.set_option("display.width", 200)
    for col in ["inflation", "auc", "auc_vs_shadow_road", "p_median", "p_over_half"]:
        print(f"\n== {col}")
        print(summary.pivot(index="measure", columns="condition", values=col)[CONDITIONS].round(3))
    plot_maps(base[40], 40, OUT_DIR / "fig_maps.png")
