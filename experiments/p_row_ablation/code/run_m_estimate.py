"""A-4 — Ước lượng m(y): bỏ nội suy hàng thiếu (−interp) / bỏ làm trơn (−smooth); protocol.md §A-4."""
import numpy as np
import pandas as pd

import run_ablation as A
from pothole_shadow.baselines.baselines import _default_post, _finish, preprocess_gray
from pothole_shadow.proposed import p_row
from pothole_shadow.proposed.baseline import (fill_missing_rows, local_std, median_roughness_per_row,
                                              remove_illumination_median, smooth_along_rows)

MIN_PX = 20


def row_medians_variant(sw: np.ndarray, road: np.ndarray, fill: str, smooth: bool) -> np.ndarray:
    """m(y) theo biến thể: fill = "interp" (nội suy) | "global" (trung vị σ_W toàn mặt đường); smooth = Gauss σ 10 hàng."""
    m = median_roughness_per_row(sw, road, MIN_PX)
    if fill == "interp":
        m = fill_missing_rows(m)
    else:
        m = np.where(np.isnan(m), np.median(sw[road]), m).astype(np.float32)
    return smooth_along_rows(m, 10.0) if smooth else m


def p_row_variant(rgb, lane, fill="interp", smooth=True, median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05):
    """P_row với bước ước lượng m(y) thay được: ổ gà ⇔ σ_W / m(y) > rel_thr VÀ σ_W > fixed_thr."""
    _, blurred, road = preprocess_gray(rgb, lane, 3)
    sw = local_std(remove_illumination_median(blurred, median_k), road, win)
    if np.isnan(median_roughness_per_row(sw, road, MIN_PX)).all():
        raw = np.zeros_like(road)                       # giống row_relative: không hàng nào đủ pixel
    else:
        m = np.maximum(row_medians_variant(sw, road, fill, smooth), 1e-6)
        raw = road & (sw / m.reshape(-1, 1) > rel_thr) & (sw > fixed_thr)
    return _finish(raw, road, _default_post(7, 7, 300), False, {}, {})


def sparse_row_pixel_pct(samples) -> float:
    """% pixel mặt đường nằm trong các hàng có < MIN_PX pixel đường (cộng dồn trên mọi ảnh)."""
    sparse = total = 0
    for s in samples:
        road = s.lane_mask > 0
        per_row = road.sum(1)
        sparse += int(per_row[per_row < MIN_PX].sum())
        total += int(per_row.sum())
    return 100.0 * sparse / max(total, 1)


A.METHODS = {
    "P_row": p_row,
    "-interp": lambda rgb, lane: p_row_variant(rgb, lane, fill="global"),
    "-smooth": lambda rgb, lane: p_row_variant(rgb, lane, smooth=False),
}

if __name__ == "__main__":
    # tự kiểm: biến thể đầy đủ phải trùng 100% với p_row
    rng = np.random.default_rng(0)
    img = rng.normal(120, 20, (240, 320, 3)).clip(0, 255).astype(np.uint8)
    img[100:160, 100:180] = rng.integers(0, 255, (60, 80, 3))
    lane = np.zeros((240, 320), np.uint8); lane[20:, 30:300] = 1; lane[20:40, 30:290] = 0   # vài hàng thưa
    assert np.array_equal(p_row_variant(img, lane), p_row(img, lane))

    ds, indices = A.load_dev_samples()
    print(f"% pixel đường trong hàng < {MIN_PX} px (tập A): {sparse_row_pixel_pct(ds[i] for i in indices):.3f}%")
    pd.set_option("display.width", 200)
    _, table_a = A.run_dev_mixed()
    table_a.to_csv(A.OUT_DIR / "m_estimate_dev_mixed_summary.csv", index=False)
    print("== A: DEV không bóng\n", table_a.round(4).to_string(index=False))
    _, table_b = A.run_synthetic()
    table_b.to_csv(A.OUT_DIR / "m_estimate_synthetic_summary.csv")
    print("\n== B: bóng nhân tạo k = 0.4\n", table_b.round(4).to_string())
