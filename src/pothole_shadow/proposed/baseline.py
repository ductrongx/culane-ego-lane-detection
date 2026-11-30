"""
Phương pháp đề xuất P_row và các biến thể vùng gom (P_col, P_cross, P_and, P_or).
Lý thuyết: docs/proposed_method_theory.md (mục "P_row — toàn bộ pipeline").
Chỉ giữ nhánh khử chiếu sáng bằng median (illum="median" của texture_seg.py).

    ① gray, blurred, road = preprocess_gray(...)            (RGB → xám → Gauss 3×3)
    ② x   = ln(I + 1) − ln(median_k(I) + 1)                 (khử nắng/bóng, giữ chi tiết nhỏ)
    ③ σ_W = sqrt(E_W[x²] − E_W[x]²)                         (độ nhám, ô win×win, chỉ trên mặt đường)
    ④ ổ gà ⇔ σ_W / median_hàng(σ_W) > rel_thr  VÀ  σ_W > fixed_thr
    ⑤ hậu xử lý chung với baseline (_finish)

Giao diện giống mọi baseline: p_row(image_rgb, lane_mask, return_steps=False) → mask bool | SegResult.
Bảng tra PROPOSED (tên → hàm) dùng giống BASELINES.
"""
from typing import Callable, Dict

import cv2
import numpy as np

from ..baselines.baselines import Output, _default_post, _finish, preprocess_gray
from .texture_seg import cross_relative


def remove_illumination_median(gray_u8: np.ndarray, k: int) -> np.ndarray:
    """
    Khử chiếu sáng bằng median (giữ viền bóng):
        x = ln(I + 1) − ln(median_k(I) + 1)
    """
    k = k + 1 - k % 2                                       # medianBlur cần k lẻ
    med = cv2.medianBlur(gray_u8, k)
    return np.log(gray_u8.astype(np.float32) + 1) - np.log(med.astype(np.float32) + 1)


def local_std(x: np.ndarray, valid: np.ndarray, win: int) -> np.ndarray:
    """
    Độ lệch chuẩn cục bộ chỉ trên pixel valid, cửa sổ win×win:
        σ_W = sqrt( E_W[x²] − E_W[x]² ),   E_W[f] = box(f·v) / box(v)
    """
    v = valid.astype(np.float32)
    xv = x.astype(np.float32) * v                           # xoá pixel ngoài đường về 0
    n = np.maximum(cv2.boxFilter(v, -1, (win, win)), 1e-6)  # tránh 0/0 khi cửa sổ ngoài đường
    mean = cv2.boxFilter(xv, -1, (win, win)) / n
    mean_sq = cv2.boxFilter(xv * x, -1, (win, win)) / n
    return np.sqrt(np.maximum(mean_sq - mean ** 2, 0.0))   # sai số float có thể làm hiệu âm nhẹ


def median_roughness_per_row(sw: np.ndarray, valid: np.ndarray, min_px: int) -> np.ndarray:
    """
    Độ nhám "bình thường" của từng hàng:
        m(y) = median{ σ_W(x, y) : (x, y) ∈ mặt đường }
    Hàng có ít hơn min_px pixel đường → NaN (quá ít để tin).
    """
    num_rows = sw.shape[0]
    row_medians = np.full(num_rows, np.nan, np.float32)
    for y in range(num_rows):
        road_values = sw[y][valid[y]]                       # σ_W của các pixel đường trên hàng y
        if road_values.size >= min_px:
            row_medians[y] = np.median(road_values)
    return row_medians


def fill_missing_rows(row_medians: np.ndarray) -> np.ndarray:
    """Lấp hàng NaN bằng nội suy tuyến tính từ 2 hàng tốt gần nhất: m(y) = nội suy(m(y₁), m(y₂))."""
    all_rows = np.arange(len(row_medians))
    good_rows = np.flatnonzero(np.isfinite(row_medians))
    return np.interp(all_rows, good_rows, row_medians[good_rows]).astype(np.float32)


def smooth_along_rows(row_medians: np.ndarray, sigma: float) -> np.ndarray:
    """Làm trơn m(y) theo y bằng Gauss: m̃ = G_σ * m (độ nhám bình thường đổi từ từ theo khoảng cách)."""
    as_column = row_medians.reshape(-1, 1)                  # cv2 cần ảnh 2D: 1 cột, H hàng
    smoothed = cv2.GaussianBlur(as_column, ksize=(1, 0), sigmaX=0.1, sigmaY=sigma)
    return smoothed.ravel()


def row_relative(sw: np.ndarray, valid: np.ndarray, smooth: float = 10.0, min_px: int = 20) -> np.ndarray:
    """
    Độ nhám tương đối theo hàng (cùng hàng ≈ cùng khoảng cách tới camera):
        r(x, y) = σ_W(x, y) / m̃(y)
    r = 1: nhám như đường bình thường; r = 3: nhám gấp 3 lần.
    """
    row_medians = median_roughness_per_row(sw, valid, min_px)
    if np.all(np.isnan(row_medians)):                       # không hàng nào đủ pixel đường
        return np.zeros_like(sw)
    row_medians = fill_missing_rows(row_medians)
    row_medians = smooth_along_rows(row_medians, smooth)
    row_medians = np.maximum(row_medians, 1e-6)             # tránh chia 0
    return sw / row_medians.reshape(-1, 1)                  # hàng y chia cho m̃(y)


def p_row(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    median_k: int = 15,
    win: int = 31,
    rel_thr: float = 2.0,
    fixed_thr: float = 0.05,
    return_steps: bool = False,
) -> Output:
    """P_row: ổ gà ⇔ σ_W / median_hàng(σ_W) > rel_thr  VÀ  σ_W > fixed_thr (xem docstring đầu file)."""
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize=3)
    x = remove_illumination_median(blurred, median_k)
    sw = local_std(x, road, win)
    raw = road & (row_relative(sw, road) > rel_thr) & (sw > fixed_thr)

    hi = float(np.percentile(sw[road], 99.5)) if road.any() else 1.0
    steps = {"gray": gray, "illum_out": x, "sigma_w": np.clip(sw / max(hi, 1e-6) * 255, 0, 255).astype(np.uint8)}
    info = {"rel_thr": rel_thr, "fixed_thr": fixed_thr}
    return _finish(raw, road, _default_post(7, 7, 300), return_steps, steps, info)


# ----------------------------------------------------------------------------
# Biến thể của P_row: đổi vùng lấy trung vị (thí nghiệm P-N, experiments/p_neighborhood)
# ----------------------------------------------------------------------------
def p_neighborhood(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    neighborhood: str,
    median_k: int = 15,
    win: int = 31,
    rel_thr: float = 2.0,
    fixed_thr: float = 0.05,
    return_steps: bool = False,
) -> Output:
    """
    Giống P_row ở bước ②–③, khác ở vùng N lấy trung vị:
        ổ gà ⇔ σ_W / median_N(σ_W) > rel_thr  VÀ  σ_W > fixed_thr
      neighborhood = "col"   : N = cột qua pixel
                     "cross" : N = hàng ∪ cột qua pixel
                     "and"   : (theo hàng > rel_thr) VÀ (theo cột > rel_thr)
                     "or"    : (theo hàng > rel_thr) HOẶC (theo cột > rel_thr)
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize=3)
    x = remove_illumination_median(blurred, median_k)
    sw = local_std(x, road, win)

    if neighborhood == "cross":
        rel = cross_relative(sw, road) > rel_thr
    elif neighborhood in ("col", "and", "or"):
        by_col = row_relative(sw.T, road.T).T > rel_thr          # cột = hàng của ảnh chuyển vị
        by_row = row_relative(sw, road) > rel_thr
        rel = {"col": by_col, "and": by_row & by_col, "or": by_row | by_col}[neighborhood]
    else:
        raise ValueError(f"neighborhood không hợp lệ: {neighborhood}")
    raw = road & rel & (sw > fixed_thr)

    hi = float(np.percentile(sw[road], 99.5)) if road.any() else 1.0
    steps = {"gray": gray, "illum_out": x, "sigma_w": np.clip(sw / max(hi, 1e-6) * 255, 0, 255).astype(np.uint8)}
    info = {"rel_thr": rel_thr, "fixed_thr": fixed_thr}
    return _finish(raw, road, _default_post(7, 7, 300), return_steps, steps, info)


def p_col(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_col: σ_W / trung vị CỘT > 2 VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "col", **kw)


def p_cross(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_cross: σ_W / trung vị (HÀNG ∪ CỘT) > 2 VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "cross", **kw)


def p_and(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_and: (theo hàng > 2) VÀ (theo cột > 2) VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "and", **kw)


def p_or(image_rgb: np.ndarray, lane_mask: np.ndarray, **kw) -> Output:
    """P_or: (theo hàng > 2 HOẶC theo cột > 2) VÀ σ_W > 0.05."""
    return p_neighborhood(image_rgb, lane_mask, "or", **kw)


PROPOSED: Dict[str, Callable[..., Output]] = {
    "P_row": p_row,
    "P_col": p_col,
    "P_cross": p_cross,
    "P_and": p_and,
    "P_or": p_or,
}
"""Tên → hàm của phương pháp đề xuất. Dùng giống BASELINES; gộp hai bảng bằng {**BASELINES, **PROPOSED}."""
