"""Lane Demo adapter for Linh's adaptive curvature selector."""

from lane_demo import Comparison, Detector
from lane_demo.overlay import draw_lanes
from lane_curvature.baselines import b0
from lane_curvature.features import ROWS, observe, resize_image

from .method import select


def _compare(frame):
    image = resize_image(frame)
    observations = observe(image)
    chosen, _, _, _ = select(observations, image)
    return Comparison(
        baseline=draw_lanes(image, ROWS, b0(observations), (74, 175, 255)),
        proposed=draw_lanes(image, ROWS, chosen, (162, 231, 77)),
    )


def create_detector():
    return Detector(
        "B0 · Khớp đường thẳng",
        "Linh · Adaptive curvature selector",
        _compare,
        video_fps_limit=5.,
    )
