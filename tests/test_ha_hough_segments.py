"""OpenCV can return probabilistic Hough segments with or without a singleton axis."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ha import baseline  # noqa: E402


@pytest.mark.parametrize("shape", [(2, 4), (2, 1, 4)])
def test_hough_segments_accepts_both_opencv_shapes(monkeypatch, shape):
    lines = np.array([[1, 2, 3, 4], [5, 6, 7, 8]], dtype=np.int32)
    monkeypatch.setattr(baseline.cv2, "HoughLinesP", lambda *args, **kwargs: lines.reshape(shape))
    segments = baseline.hough_segments(np.zeros((10, 10), dtype=np.uint8), baseline.HoughConfig())
    np.testing.assert_array_equal(segments, lines)
    assert segments.dtype == np.float64
