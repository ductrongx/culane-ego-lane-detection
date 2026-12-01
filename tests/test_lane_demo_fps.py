"""A capped preview prepares the next result during the display interval."""

import sys
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lane_demo import Comparison, Detector  # noqa: E402
from lane_demo import media  # noqa: E402


def test_capped_preview_does_not_add_an_idle_interval_after_inference(monkeypatch):
    frame = np.zeros((2, 2, 3), dtype=np.uint8)

    class Capture:
        position = 0

        def isOpened(self):
            return True

        def get(self, prop):
            return 25. if prop == cv2.CAP_PROP_FPS else 26.

        def grab(self):
            self.position += 1
            return self.position <= 26

        def read(self):
            return self.grab(), frame

        def release(self):
            pass

    now = 0.
    previews = []

    def compare(image):
        nonlocal now
        now += .065
        return Comparison(image, image)

    def wait(position):
        nonlocal now
        now = max(now, position)
        return now

    job = media.MediaJob(Path("video.mp4"), "video", "test", Lock())
    publish = job._publish

    def record(*args, **kwargs):
        publish(*args, **kwargs)
        previews.append((job.preview.frame_number, now, job.preview.processing_ms))

    monkeypatch.setattr(media.cv2, "VideoCapture", lambda _: Capture())
    monkeypatch.setattr(media, "monotonic", lambda: now)
    monkeypatch.setattr(job, "_wait_for_frame", wait)
    monkeypatch.setattr(job, "_publish", record)

    job._video(Detector("B0", "P", compare, video_fps_limit=10.))

    assert previews[0][0] == 1
    assert previews[-1][0] == 26
    assert previews[1][1] - previews[0][1] == pytest.approx(.1)
    assert previews[1][2] == pytest.approx(65.)
