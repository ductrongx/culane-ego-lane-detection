"""
Tạo bóng nhân tạo có kiểm soát theo mô hình tạo ảnh I(x) = R(x) * L(x).

Dùng chung cho:
  - E1 (đối chứng cô lập nguyên nhân bóng C trên ảnh tier_1 không bóng),
  - E2 (thử nghiệm nhanh cơ chế khử bóng trên tập dev),
  - E4 (stress test giảm dần hệ số chiếu sáng k = 0.8 -> 0.2 để tìm điểm gãy).
"""
from typing import Tuple

import cv2
import numpy as np


def synthetic_shadow(
    lane_mask: np.ndarray,
    seed: int,
    cover: float = 0.30,
    blob_sigma: float = 40.0,
    edge_sigma: float = 4.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Sinh mặt nạ bóng ngẫu nhiên dạng tán cây nằm trong vùng mặt đường.

    Tham số:
        lane_mask  : mặt nạ mặt đường (H, W), khác 0 = mặt đường.
        seed       : hạt giống RNG cố định để tái lập thí nghiệm.
        cover      : tỉ lệ diện tích mặt đường bị phủ bóng (0..1).
        blob_sigma : độ lớn các mảng/đốm bóng (sigma Gaussian lọc nhiễu trắng).
        edge_sigma : độ mềm của mép bóng (0 = mép sắc tuyệt đối).

    Trả về:
        (hard, soft):
          - hard : np.ndarray bool (H, W) — vùng bóng nhị phân dùng để tính shadow_fp_rate.
          - soft : np.ndarray float32 (H, W) trong [0, 1] — hệ số làm tối mượt ở mép bóng.
    """
    road = np.asarray(lane_mask) > 0
    if not road.any():
        empty_b = np.zeros(road.shape, dtype=bool)
        empty_f = np.zeros(road.shape, dtype=np.float32)
        return empty_b, empty_f

    rng = np.random.default_rng(seed)
    noise = cv2.GaussianBlur(
        rng.standard_normal(road.shape).astype(np.float32),
        (0, 0),
        float(blob_sigma),
    )
    thr = float(np.quantile(noise[road], 1.0 - float(cover)))
    hard = (noise >= thr) & road
    if edge_sigma > 0:
        soft = cv2.GaussianBlur(hard.astype(np.float32), (0, 0), float(edge_sigma))
    else:
        soft = hard.astype(np.float32)
    return hard, soft


def apply_shadow(image_rgb: np.ndarray, soft_mask: np.ndarray, k: float) -> np.ndarray:
    """
    Áp hệ số chiếu sáng k (0 < k <= 1) lên vùng bóng theo mô hình nhân I' = I * L.
    k = 1.0: không bóng; k càng nhỏ: bóng càng đậm.
    """
    gain = 1.0 - (1.0 - float(k)) * soft_mask[..., None]
    return np.clip(image_rgb.astype(np.float32) * gain, 0, 255).astype(np.uint8)
