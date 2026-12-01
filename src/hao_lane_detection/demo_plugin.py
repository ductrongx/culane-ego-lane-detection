"""Compare the linear baseline and Hạo v0.2 in Lane Demo."""

from lane_curvature.features import ROWS, resize_image
from lane_demo import Comparison, Detector
from lane_demo.overlay import draw_lanes

from .baseline import b0
from .proposed import create_v02, predict


def create_detector():
    lane_detector = create_v02()

    def compare(frame):
        image = resize_image(frame)
        observations = lane_detector.observe(image)
        return Comparison(
            baseline=draw_lanes(image, ROWS, b0(observations), (74, 175, 255)),
            proposed=draw_lanes(image, ROWS, predict(observations), (162, 231, 77)),
        )

    return Detector("Hạo B0 · Khớp đường thẳng", "Hạo P v0.2 · Cặp sợi và tiếp tuyến",
                    compare, video_fps_limit=15.)
