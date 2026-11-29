"""S-2 — đo độ rộng mép, độ đậm và độ vụn của bóng thật (EVAL tier 2–3, extra) và bóng nhân tạo (S-1) để so sánh."""
import sys
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.core import apply_shadow

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "synthetic_shadow" / "code"))
from run_synthetic import make_shadow  # noqa: E402  (đúng hàm tạo bóng của S-1)

MAX_D = 15
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def signed_distance(shadow, road):
    """Khoảng cách có dấu tới mép bóng (px): dương ngoài bóng, âm trong bóng; chỉ giữ pixel mặt đường."""
    s = shadow.astype(np.uint8)
    outside = cv2.distanceTransform(1 - s, cv2.DIST_L2, 5)
    inside = cv2.distanceTransform(s, cv2.DIST_L2, 5)
    d = np.where(shadow, -inside, outside)
    return np.where(road, d, np.nan)


def edge_profile(log_i, d):
    """Hồ sơ mép trung bình: trung vị ln I theo từng khoảng cách nguyên d ∈ [−MAX_D, MAX_D]."""
    ds = np.arange(-MAX_D, MAX_D + 1)
    di = np.rint(d)
    return ds, np.array([np.median(log_i[di == k]) if np.any(di == k) else np.nan for k in ds])


def width_10_90(ds, prof):
    """
    Độ rộng mép 10–90%:  w = d(90%) − d(10%), với mức p% = lo + p·(hi − lo),
    lo = trung vị hồ sơ ở d ≤ −8 (trong bóng), hi = ở d ≥ 8 (ngoài bóng). Mép Gauss σ: w ≈ 2.56σ.
    """
    lo, hi = np.nanmedian(prof[ds <= -8]), np.nanmedian(prof[ds >= 8])
    if not np.isfinite(lo) or not np.isfinite(hi) or hi - lo < 0.1:
        return np.nan
    norm = (prof - lo) / (hi - lo)
    ok = np.isfinite(norm)
    order = np.argsort(norm[ok])     # nội suy d theo mức sáng (hồ sơ gần đơn điệu)
    return float(np.interp(0.9, norm[ok][order], ds[ok][order]) - np.interp(0.1, norm[ok][order], ds[ok][order]))


def measure_shadow(image_bgr, lane_mask, shadow_mask):
    """Trả dict: w_10_90 (px), k_hat = exp(lo − hi), fragmentation = chiều dài mép / diện tích bóng (1/px)."""
    road = lane_mask > 0
    shadow = (shadow_mask > 0) & road
    log_i = np.log(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) + 1.0)
    ds, prof = edge_profile(log_i, signed_distance(shadow, road))
    lo, hi = np.nanmedian(prof[ds <= -8]), np.nanmedian(prof[ds >= 8])
    contours, _ = cv2.findContours(shadow.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    perimeter = sum(cv2.arcLength(c, True) for c in contours)
    return {"w_10_90": width_10_90(ds, prof), "k_hat": float(np.exp(lo - hi)),
            "fragmentation": perimeter / max(int(shadow.sum()), 1),
            "shadow_pct": 100.0 * shadow.sum() / max(int(road.sum()), 1), "profile": prof}


def real_shadow_rows():
    """Đo bóng thật: EVAL tier_2/3 và extra tier_2/3 (nhãn bóng vẽ tay)."""
    rows = []
    for split in ["eval", "extra"]:
        for tier in ["tier_2", "tier_3"]:
            ds = RoadDataset(split=split, shadow_tier=tier)
            for i in range(len(ds)):
                s = ds[i]
                if s.shadow_mask is None or not (s.shadow_mask > 0).any():
                    continue
                rows.append({"group": f"thật · {split}", "tier": tier, "sample_id": s.sample_id,
                             **measure_shadow(s.image_bgr, s.lane_mask, s.shadow_mask)})
    return rows


def synthetic_rows(k=0.4):
    """Đo bóng nhân tạo S-1 (soft / sharp / dapple, k = 0.4) trên 20 ảnh DEV — mốc hiệu chuẩn."""
    ds = RoadDataset(split="dev", only_potholes=True)
    rows = []
    for i in range(0, len(ds), 20):
        s = ds[i]
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        for shadow_type in ["soft", "sharp", "dapple"]:
            hard, soft = make_shadow(s, i, shadow_type)
            bgr = cv2.cvtColor(apply_shadow(rgb, soft, k), cv2.COLOR_RGB2BGR)
            rows.append({"group": f"nhân tạo · {shadow_type}", "tier": "-", "sample_id": s.sample_id,
                         **measure_shadow(bgr, s.lane_mask, (hard * 255).astype(np.uint8))})
    return rows


def plot_results(df, out_path):
    """3 ô: hồ sơ mép trung bình theo nhóm, phân bố độ rộng mép, phân bố độ vụn."""
    groups = list(dict.fromkeys(df.group))
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.5))
    ds = np.arange(-MAX_D, MAX_D + 1)
    for g in groups:
        profs = np.stack(df[df.group == g].profile.to_numpy())
        lo = np.nanmedian(profs[:, ds <= -8], axis=1, keepdims=True)
        hi = np.nanmedian(profs[:, ds >= 8], axis=1, keepdims=True)
        norm = (profs - lo) / np.where(hi - lo > 0.1, hi - lo, np.nan)
        axes[0].plot(ds, np.nanmedian(norm, axis=0), marker=".", label=g, lw=2.5 if g.startswith("thật") else 1.2)
    axes[0].set_xlabel("khoảng cách tới mép bóng (px), âm = trong bóng")
    axes[0].set_ylabel("ln I chuẩn hoá (0 = trong bóng, 1 = ngoài)")
    axes[0].set_title("Hồ sơ mép bóng trung bình")
    axes[0].legend(fontsize=8)
    for ax, col, title in [(axes[1], "w_10_90", "Độ rộng mép 10–90% (px) — nhỏ = sắc"),
                           (axes[2], "fragmentation", "Độ vụn = chiều dài mép / diện tích — lớn = lốm đốm")]:
        ax.boxplot([df[df.group == g][col].dropna() for g in groups], tick_labels=[g.replace(" · ", "\n") for g in groups])
        for j, g in enumerate(groups, start=1):
            v = df[df.group == g][col].dropna()
            ax.scatter(np.full(len(v), j) + np.random.default_rng(0).uniform(-0.12, 0.12, len(v)), v, s=12, alpha=0.6)
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.3)
    for ax in axes:
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)


if __name__ == "__main__":
    # tự kiểm: mép Gauss σ = 4 trên ảnh phẳng cho w ≈ 2.56·4 ≈ 10 px
    flat = np.full((200, 200), 150, np.float32)
    mask = np.zeros((200, 200), bool)
    mask[:, 100:] = True
    soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 4)
    img = cv2.cvtColor((flat * (1 - 0.6 * soft)).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    w = measure_shadow(img, np.full((200, 200), 255, np.uint8), mask.astype(np.uint8) * 255)["w_10_90"]
    assert 8.5 < w < 11.5, w

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(real_shadow_rows() + synthetic_rows())
    df.drop(columns="profile").to_csv(OUT_DIR / "per_image.csv", index=False)
    summary = df.groupby("group", sort=False)[["w_10_90", "k_hat", "fragmentation", "shadow_pct"]].agg(["median", "count"])
    summary.to_csv(OUT_DIR / "summary.csv")
    pd.set_option("display.width", 200)
    print(summary.round(3))
    plot_results(df, OUT_DIR / "fig_profile.png")
