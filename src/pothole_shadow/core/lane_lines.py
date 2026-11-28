"""
Phát hiện vạch sơn / mép lề (đoạn thẳng dài) bằng Hough, để loại khỏi vùng xét ổ gà.

Lý do: vạch sơn và mép lề có cạnh mạnh → bị cả baseline (độ tối/sáng) lẫn P (độ nhám σ_W)
tô nhầm thành ổ gà. Ổ gà hiếm khi có cạnh THẲNG và DÀI, nên đoạn thẳng dài ≈ không phải ổ gà.
"""
from typing import Callable

import cv2
import numpy as np


def hough_line_mask(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    canny_lo: int = 50,
    canny_hi: int = 150,
    hough_thr: int = 60,
    min_len: int = 80,
    max_gap: int = 10,
    thickness: int = 15,
) -> np.ndarray:
    """
    Mặt nạ bool các đoạn thẳng dài trong mặt đường.
      1. Xám → Gaussian 5×5 → Canny(canny_lo, canny_hi), chỉ giữ cạnh trong lane_mask.
      2. HoughLinesP: đoạn thẳng có ≥ hough_thr phiếu, dài ≥ min_len px, nối khe ≤ max_gap px.
         (Hough: mỗi điểm cạnh bỏ phiếu cho mọi đường ρ = x·cosθ + y·sinθ đi qua nó.)
      3. Vẽ mỗi đoạn dày `thickness` px (phủ cả bề rộng vạch sơn).
    """
    gray = cv2.GaussianBlur(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    edges = cv2.Canny(gray, canny_lo, canny_hi)
    edges[np.asarray(lane_mask) == 0] = 0
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, hough_thr, minLineLength=min_len, maxLineGap=max_gap)
    out = np.zeros(edges.shape, np.uint8)
    for x1, y1, x2, y2 in (lines.reshape(-1, 4) if lines is not None else []):
        cv2.line(out, (int(x1), int(y1)), (int(x2), int(y2)), 1, thickness)
    return out > 0


def with_line_suppression(seg_fn: Callable, **hough_kw) -> Callable:
    """
    Bọc một hàm phân đoạn bất kỳ fn(image_rgb, lane_mask, ...): bỏ vùng vạch Hough khỏi
    lane_mask TRƯỚC khi gọi fn → vạch không bị tô, và (với P) không kéo lệch ngưỡng Otsu.
    """
    def wrapped(image_rgb, lane_mask, **kw):
        lines = hough_line_mask(image_rgb, lane_mask, **hough_kw)
        lane2 = np.where(lines, 0, lane_mask).astype(np.asarray(lane_mask).dtype)
        return seg_fn(image_rgb, lane2, **kw)
    return wrapped
