"""Phiên bản của Hà cho bài toán hai biên làn xe trên đường cong (CULane, data_2).

Baseline: Canny + Hough (mô hình đường thẳng).
P: mô hình làn hyperbol (Kluge) x = k/(y − h) + b·(y − h) + c, hai biên chung k và h, khớp bằng RANSAC.
Đầu ra của mọi phương pháp: mảng (2, 22) vị trí x của biên trái / phải tại các hàng ROWS (lane_curvature.features).
"""
from .baseline import hough_baseline
from .common import BarConfig, bar_points
from .proposed import HyperbolaConfig, hyperbola_ransac

__all__ = ["BarConfig", "HyperbolaConfig", "bar_points", "hough_baseline", "hyperbola_ransac"]
