"""
Phương pháp đề xuất P: khử chiếu sáng (log / homomorphic) → độ nhám σ_W → Otsu → hậu xử lý.

Lý thuyết: docs/proposed_method_theory.md. Giao diện giống baselines.py
(fn(image_rgb, lane_mask, **params, return_steps=False) → mask bool | SegResult),
và dùng CHUNG hậu xử lý với baseline, để so sánh chỉ khác ở bước ②–③.

Tham số `illum` chọn biến thể cho ablation (E3):
    "none"        : σ_W tính trên cường độ I        (không khử chiếu sáng)
    "log"         : σ_W tính trên ln I               (chỉ đổi phép nhân → cộng)
    "homomorphic" : σ_W tính trên ảnh lọc đồng hình  (P đầy đủ)
    "median"      : σ_W tính trên ln I − median_k(ln I)  (khử chiếu sáng giữ viền)
    "homomorphic_freq" : lọc đồng hình miền tần số (FFT + H(u,v)), cùng σ, γ_L, γ_H
"""
from typing import Optional

import cv2
import numpy as np

from ..baselines.baselines import SegResult, _default_post, _finish, otsu_threshold, preprocess_gray


def log_intensity(gray: np.ndarray, eps: float = 1.0) -> np.ndarray:
    """Đổi mô hình nhân sang cộng: f = ln(I + eps)  ⇒  ln I = ln R + ln L."""
    return np.log(gray.astype(np.float32) + eps)


def homomorphic_spatial(f: np.ndarray, sigma: float, gamma_l: float, gamma_h: float) -> np.ndarray:
    """
    Lọc đồng hình dạng không gian (tương đương H(u,v) Gauss "hằng số trừ Gauss"):
        g = γ_H · f − (γ_H − γ_L) · (G_σ * f)
    Tần số thấp (≈ ln L) bị nhân γ_L, tần số cao (≈ ln R) bị nhân γ_H.
    """
    low = cv2.GaussianBlur(f, (0, 0), sigma)
    return gamma_h * f - (gamma_h - gamma_l) * low


def median_retinex(gray_u8: np.ndarray, k: int) -> np.ndarray:
    """
    Khử chiếu sáng bằng bộ lọc GIỮ VIỀN (median) thay cho Gauss:
        g = ln(I + 1) − ln(median_k(I) + 1)      (= ln I − median_k(ln I), vì ln đơn điệu)
    Median giữ nguyên bậc thang của viền bóng lớn hơn k/2 → phần dư ≈ 0 ở viền;
    chi tiết nhỏ hơn k/2 (hạt đá, kết cấu ổ gà) nằm lại trong phần dư.
    """
    k = k + 1 - k % 2                                  # medianBlur cần k lẻ
    med = cv2.medianBlur(gray_u8, k)
    return log_intensity(gray_u8) - log_intensity(med)


def homomorphic_frequency(f: np.ndarray, sigma: float, gamma_l: float, gamma_h: float) -> np.ndarray:
    """
    Lọc đồng hình MIỀN TẦN SỐ (Gonzalez & Woods):
        g = F⁻¹{ H(u,v) · F{f} },   H(u,v) = γ_L + (γ_H − γ_L) · [1 − exp(−D²(u,v) / (2·D0²))]
    D tính theo chu kỳ/pixel, D0 = 1 / (2πσ) ⇒ cùng tần số cắt với homomorphic_spatial(σ).
    Ảnh được đệm phản chiếu trước FFT để mép ảnh không gây vòng (wrap-around).
    """
    pad = int(3 * sigma)
    fp = cv2.copyMakeBorder(f.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REFLECT)
    u = np.fft.fftfreq(fp.shape[0])[:, None]
    v = np.fft.fftfreq(fp.shape[1])[None, :]
    d0 = 1.0 / (2 * np.pi * sigma)
    H = gamma_l + (gamma_h - gamma_l) * (1 - np.exp(-(u ** 2 + v ** 2) / (2 * d0 ** 2)))
    g = np.real(np.fft.ifft2(H * np.fft.fft2(fp)))
    return g[pad:pad + f.shape[0], pad:pad + f.shape[1]].astype(np.float32)


def local_std(x: np.ndarray, valid: np.ndarray, win: int) -> np.ndarray:
    """
    Độ lệch chuẩn cục bộ chỉ trên pixel mặt đường, cửa sổ win×win (box filter, O(1)/pixel):
        σ_W = sqrt( E_W[x²] − E_W[x]² ),   E_W lấy trung bình có trọng số theo valid.
    Chuẩn hoá theo valid để mép LANE (nền đen) không tạo ra "độ nhám" giả.
    """
    v = valid.astype(np.float32)
    xv = x.astype(np.float32) * v
    n = cv2.boxFilter(v, -1, (win, win), normalize=True)
    mean = cv2.boxFilter(xv, -1, (win, win), normalize=True) / np.maximum(n, 1e-6)
    mean_sq = cv2.boxFilter(xv * x, -1, (win, win), normalize=True) / np.maximum(n, 1e-6)
    return np.sqrt(np.maximum(mean_sq - mean ** 2, 0.0))


def row_relative(sw: np.ndarray, valid: np.ndarray, smooth: float = 10.0, min_px: int = 20) -> np.ndarray:
    """
    Độ nhám tương đối theo hàng (cùng hàng ≈ cùng khoảng cách tới camera):
        r(x, y) = σ_W(x, y) / m(y),   m(y) = median{ σ_W(x', y) : (x', y) ∈ mặt đường }
    m(y) được nội suy qua các hàng có < min_px pixel mặt đường và làm trơn theo y (Gauss, smooth hàng).
    """
    H = sw.shape[0]
    med = np.full(H, np.nan, np.float32)
    for y in range(H):
        v = sw[y][valid[y]]
        if v.size >= min_px:
            med[y] = np.median(v)
    ok = np.isfinite(med)
    if not ok.any():
        return np.zeros_like(sw)
    med = np.interp(np.arange(H), np.flatnonzero(ok), med[ok]).astype(np.float32)
    med = cv2.GaussianBlur(
        med.reshape(-1, 1), 
        (1, 0), sigmaX=0.1, 
        sigmaY=smooth
    ).ravel()
    return sw / np.maximum(med, 1e-6)[:, None]


def cross_relative(sw: np.ndarray, valid: np.ndarray, sw_max: float = 0.25, chunk: int = 50_000) -> np.ndarray:
    """
    Độ nhám tương đối theo chữ thập (hàng ∪ cột qua pixel):
        r(x, y) = σ_W(x, y) / median{ σ_W trên mặt đường của hàng y ∪ cột x }
    σ_W lượng tử về 256 mức trên [0, sw_max]; trung vị của hợp = bin đầu tiên có
        C_hàng[y, bin] + C_cột[x, bin] ≥ (n_hàng + n_cột) / 2     (C = histogram tích luỹ).
    Chép từ experiments/p_neighborhood (P-N).
    """
    scale = 255.0 / sw_max
    q = np.clip(sw * scale, 0, 255).astype(np.uint8)
    rows = np.stack([np.bincount(q[y][valid[y]], minlength=256) for y in range(q.shape[0])]).cumsum(1).astype(np.int32)
    cols = np.stack([np.bincount(q[:, x][valid[:, x]], minlength=256) for x in range(q.shape[1])]).cumsum(1).astype(np.int32)
    med = np.full(sw.shape, np.inf, np.float32)
    ys, xs = np.nonzero(valid)
    for i in range(0, len(ys), chunk):                      # theo khối để giữ bộ nhớ nhỏ
        y, x = ys[i:i + chunk], xs[i:i + chunk]
        cum = rows[y] + cols[x]
        med[y, x] = np.argmax(cum >= cum[:, -1:] / 2.0, axis=1) / scale
    return sw / np.maximum(med, 1e-3)


def remove_illumination(blurred: np.ndarray, illum: str, sigma: float = 30.0, gamma_l: float = 0.5,
                        gamma_h: float = 1.5, median_k: int = 31) -> np.ndarray:
    """Bước ② của P: trả ảnh đã khử chiếu sáng theo `illum` (none / log / homomorphic / median / homomorphic_freq)."""
    if illum == "none":
        return blurred.astype(np.float32)
    if illum == "log":
        return log_intensity(blurred)
    if illum == "homomorphic":
        return homomorphic_spatial(log_intensity(blurred), sigma, gamma_l, gamma_h)
    if illum == "median":
        return median_retinex(blurred, median_k)
    if illum == "homomorphic_freq":
        return homomorphic_frequency(log_intensity(blurred), sigma, gamma_l, gamma_h)
    raise ValueError(f"illum không hợp lệ: {illum}")


def texture_segment(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    illum: str = "homomorphic",
    sigma: float = 30.0,
    gamma_l: float = 0.5,
    gamma_h: float = 1.5,
    win: int = 15,
    min_eta: float = 0.0,
    fixed_thr: Optional[float] = None,
    rel_thr: Optional[float] = None,
    median_k: int = 31,
    blur_ksize: int = 3,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
):
    """
    P — phân đoạn ổ gà theo KẾT CẤU (độ nhám) thay vì độ tối.

    Các bước:
      ② khử chiếu sáng theo `illum` (none / log / homomorphic),
      ③ σ_W cửa sổ `win` trên ảnh đã khử, rồi Otsu trên σ_W của mặt đường: σ_W > t → ổ gà,
         nếu độ tách lớp eta < min_eta thì coi như ảnh không có ổ gà;
         hoặc nếu fixed_thr được đặt: σ_W > fixed_thr (bỏ Otsu),
         hoặc nếu rel_thr được đặt: σ_W / median_hàng(σ_W) > rel_thr (xem row_relative);
         đặt cả fixed_thr lẫn rel_thr ⇒ pixel phải thoả cả hai,
      ④ hậu xử lý chung (mở/đóng/cắt LANE/bỏ vùng nhỏ).
    """
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    feat_in = remove_illumination(blurred, illum, sigma, gamma_l, gamma_h, median_k)

    sw = local_std(feat_in, road, win)
    vals = sw[road]
    hi = float(np.percentile(vals, 99.5)) if vals.size else 1.0
    sw_u8 = np.clip(sw / max(hi, 1e-6) * 255.0, 0, 255).astype(np.uint8)  # Otsu cần thang 0..255
    t, eta = otsu_threshold(sw_u8[road])
    if rel_thr is not None or fixed_thr is not None:   # đặt cả hai ⇒ phải thoả CẢ HAI (AND)
        raw = road.copy()
        if rel_thr is not None:      # nhám hơn mặt đường cùng khoảng cách bao nhiêu lần
            raw &= row_relative(sw, road) > rel_thr
        if fixed_thr is not None:    # đủ nhám tuyệt đối (σ_W gốc, không chuẩn hoá theo ảnh)
            raw &= sw > fixed_thr
    else:
        raw = (sw_u8 > t) if eta >= min_eta else np.zeros_like(road)

    steps = {"gray": gray, "illum_out": feat_in, "sigma_w": sw_u8}
    info = {"threshold": float(t), "otsu_eta": eta}
    return _finish(raw, road, _default_post(open_ksize, close_ksize, min_area), return_steps, steps, info)
