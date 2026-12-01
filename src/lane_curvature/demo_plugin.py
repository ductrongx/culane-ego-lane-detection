"""Adapter for the B0 and P implementations used in the lane experiments."""

from lane_demo import Comparison, Detector
from lane_demo.overlay import draw_lanes

from .baselines import b0
from .features import ROWS, observe, resize_image
from .proposed import proposed
from .video_follow import PaintLaneTracker


def _compare(frame):
    image = resize_image(frame)
    observed = observe(image)
    return Comparison(
        draw_lanes(image, ROWS, b0(observed), (74, 175, 255)),
        draw_lanes(image, ROWS, proposed(observed).x, (162, 231, 77)),
    )


def create_detector():
    tracker = PaintLaneTracker()

    def compare_video(frame):
        image = resize_image(frame)
        observed = observe(image)
        baseline = b0(observed)
        lanes = tracker.update(image, observed, baseline)
        return Comparison(
            draw_lanes(image, ROWS, baseline, (74, 175, 255)),
            draw_lanes(image, ROWS, lanes, (162, 231, 77)),
        )

    return Detector("B0 · Khớp đường thẳng", "P · Kiểm tra cặp biên theo tâm vạch", _compare,
                    compare_video=compare_video, video_proposed_label="P video · Bám vạch theo chuyển động")
