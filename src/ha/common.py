"""Bước chung của baseline và P: ROI → mặt nạ vạch sáng (top-hat ∧ màu sơn) → điểm TÂM vạch theo từng hàng.

Hai phương pháp dùng CHUNG các điểm này, nên chênh lệch kết quả chỉ đến từ mô hình hình học
(đường thẳng của Hough so với hyperbol của P).

Vì sao dùng tâm vạch thay cho cạnh Canny: nhãn CULane nằm ở GIỮA vạch sơn; mỗi vạch cho hai cạnh Canny
cách nhau bằng bề rộng vạch (5–15 px ở gần) → khớp lên một cạnh đã lệch vài px so với nhãn.
"""
from dataclasses import dataclass

import cv2
import numpy as np

from lane_curvature.features import ROWS, SIZE, resize_image

W, H = SIZE                      # 640 × 360
ROI_TOP, ROI_BOTTOM = 200, 272   # dưới 272 thường là nắp ca-pô trên CULane (giống giới hạn 270 của Đức)


@dataclass(frozen=True)
class BarConfig:
    tophat_width: int = 21        # phần tử cấu trúc ngang 1×w: vạch hẹp hơn w được giữ lại
    tophat_thr: float = 10.0      # vạch phải sáng hơn nền xung quanh ít nhất ngần này mức xám
    min_run: int = 2              # bề rộng vạch trên một hàng (px)
    max_run: int = 30
    paint_dilate: int = 5


def roi_mask() -> np.ndarray:
    """Hình thang ROI: từ hàng ROI_TOP đến ROI_BOTTOM, hẹp dần lên phía chân trời."""
    mask = np.zeros((H, W), np.uint8)
    poly = np.array([[0, ROI_BOTTOM], [W - 1, ROI_BOTTOM], [int(0.80 * W), ROI_TOP], [int(0.20 * W), ROI_TOP]])
    cv2.fillPoly(mask, [poly.astype(np.int32)], 255)
    return mask > 0


def paint_mask(image: np.ndarray, dilate: int) -> np.ndarray:
    """Vùng có màu của sơn kẻ đường: trắng (bão hoà thấp, sáng) hoặc vàng."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 90), (180, 70, 255))
    yellow = cv2.inRange(hsv, (12, 60, 80), (45, 255, 255))
    return cv2.dilate(white | yellow, np.ones((dilate, dilate), np.uint8)) > 0


def bar_map(image: np.ndarray, cfg: BarConfig = BarConfig()) -> dict:
    """Ảnh trung gian: gray, tophat, roi, paint, bars (= vạch sáng hẹp, màu sơn, trong ROI)."""
    image = resize_image(image)
    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (3, 3), 0)
    # top-hat trắng: gray − mở(gray). Mở bằng đoạn ngang 1×w xoá mọi vật sáng hẹp hơn w → hiệu = vạch sáng hẹp
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, np.ones((1, cfg.tophat_width), np.uint8)).astype(np.float32)
    roi = roi_mask()
    paint = paint_mask(image, cfg.paint_dilate)
    bars = (tophat >= cfg.tophat_thr) & paint & roi
    return {"image": image, "gray": gray, "tophat": tophat, "roi": roi, "paint": paint, "bars": bars}


def bar_points(image: np.ndarray, cfg: BarConfig = BarConfig()):
    """Tâm của mỗi đoạn vạch liên tục trên từng hàng: trả (x, y, steps)."""
    steps = bar_map(image, cfg)
    bars = steps["bars"]
    xs, ys = [], []
    for y in range(ROI_TOP, ROI_BOTTOM + 1):
        row = bars[y].astype(np.int8)
        d = np.diff(np.r_[0, row, 0])
        starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        width = ends - starts
        ok = (width >= cfg.min_run) & (width <= cfg.max_run)
        xs.append((starts[ok] + ends[ok] - 1) / 2.0)
        ys.append(np.full(ok.sum(), y, np.float64))
    return np.concatenate(xs), np.concatenate(ys), steps


def eval_rows() -> np.ndarray:
    return ROWS.astype(np.float64)
