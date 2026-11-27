"""
Hậu xử lý mặt nạ nhị phân (bước ④ trong TOPIC.md §2.3).

Dùng chung cho baseline (baselines.py) và phương pháp đề xuất P, để khi so sánh
thì phần khác nhau CHỈ nằm ở bước ②–③ (khử bóng + phân đoạn).

Mọi hàm nhận mặt nạ bool / uint8 (khác 0 = tiền cảnh) và trả mặt nạ bool.
"""
from typing import Dict, Optional, Tuple, Union

import cv2
import numpy as np


def as_bool(mask: np.ndarray) -> np.ndarray:
    """Chuyển mặt nạ bất kỳ (bool, 0/1, 0/255) về bool."""
    return np.asarray(mask) > 0


def _ellipse(ksize: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))


def morph_open(mask: np.ndarray, ksize: int = 7) -> np.ndarray:
    """
    Mở hình thái học (co rồi giãn) với phần tử cấu trúc elip ksize×ksize.
    Xóa các đốm/sợi mảnh hơn ~ksize pixel (hạt nhựa, vết nứt mảnh).
    ksize <= 1 → giữ nguyên.
    """
    m = as_bool(mask)
    if ksize <= 1:
        return m
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, _ellipse(ksize)) > 0


def morph_close(mask: np.ndarray, ksize: int = 7) -> np.ndarray:
    """
    Đóng hình thái học (giãn rồi co) với phần tử cấu trúc elip ksize×ksize.
    Lấp lỗ / khe hở nhỏ hơn ~ksize pixel bên trong vùng ổ gà.
    ksize <= 1 → giữ nguyên.
    """
    m = as_bool(mask)
    if ksize <= 1:
        return m
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, _ellipse(ksize)) > 0


def remove_small_components(mask: np.ndarray, min_area: int = 300, connectivity: int = 8) -> np.ndarray:
    """Loại các thành phần liên thông có diện tích < min_area pixel."""
    m = as_bool(mask)
    if min_area <= 1 or not m.any():
        return m
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=connectivity)
    keep = np.zeros(n, dtype=bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
    return keep[labels]


def postprocess(
    mask: np.ndarray,
    lane_mask: Optional[np.ndarray] = None,
    open_ksize: int = 7,
    close_ksize: int = 7,
    min_area: int = 300,
    return_steps: bool = False,
) -> Union[np.ndarray, Tuple[np.ndarray, Dict[str, np.ndarray]]]:
    """
    Làm sạch mặt nạ phân đoạn thô: mở → đóng → (cắt lại theo mặt đường) → bỏ vùng nhỏ.

    Thứ tự mở trước, đóng sau: mở xóa nhiễu hạt trước để phép đóng không nối các
    đốm nhiễu thành vùng lớn. Sau phép đóng mặt nạ có thể lan ra ngoài mặt đường
    ở mép LANE, nên cắt lại theo lane_mask trước khi lọc diện tích.

    Tham số mặc định (7, 7, 300) theo baseline mô tả ở TOPIC.md §8.

    Giả định ngầm:
      - Ổ gà là vùng liền khối, đủ dày (> open_ksize px) và đủ lớn (>= min_area px).
        Ổ gà nhỏ / xa camera hoặc dạng rãnh mảnh sẽ bị xóa (FN có chủ đích).
      - Các lỗ nhỏ hơn close_ksize bên trong ổ gà là nhiễu, không phải mặt đường lành.

    Trả về mặt nạ bool; nếu return_steps=True trả thêm dict ảnh trung gian
    {'post_open', 'post_close', 'post_final'}.
    """
    opened = morph_open(mask, open_ksize)
    closed = morph_close(opened, close_ksize)
    if lane_mask is not None:
        closed = closed & as_bool(lane_mask)
    final = remove_small_components(closed, min_area)
    if return_steps:
        return final, {"post_open": opened, "post_close": closed, "post_final": final}
    return final
