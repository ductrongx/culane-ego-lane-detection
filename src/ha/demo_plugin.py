"""Lane Demo adapter for the Hà CULane methods."""

from lane_curvature.features import ROWS
from lane_demo import Comparison, Detector
from lane_demo.overlay import draw_lanes

from .proposed import HyperbolaConfig, hyperbola_ransac


# E2 configuration for data_2. Keep the adapter portable across checkouts.
DEMO_CONFIG = HyperbolaConfig(ridge_k=.05, hood_alpha=.95, win_px=3, win_rows=6)


def _compare(frame):
    curves, steps = hyperbola_ransac(frame, cfg=DEMO_CONFIG, return_steps=True)
    image = steps["image"]
    # P already computes the same Hough baseline before fitting its curve.
    return Comparison(
        baseline=draw_lanes(image, ROWS, steps["baseline"], (74, 175, 255)),
        proposed=draw_lanes(image, ROWS, curves, (162, 231, 77)),
    )


def create_detector():
    return Detector("Hà B · Hough với RANSAC dự phòng", "Hà P · Hyperbol + RANSAC", _compare)
