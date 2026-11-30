import cv2
import numpy as np

from pothole_shadow.baselines import BASELINES, adaptive_threshold_v2


def test_filters_contours_at_640px_and_restores_the_source_shape():
    frame = np.full((240, 640, 3), 190, dtype=np.uint8)
    dark = (48, 48, 48)
    cv2.rectangle(frame, (32, 50), (63, 76), dark, -1)
    cv2.rectangle(frame, (113, 52), (125, 64), dark, -1)
    cv2.rectangle(frame, (181, 43), (230, 92), dark, -1)
    cv2.rectangle(frame, (276, 63), (341, 73), dark, -1)
    concave = np.array([(385, 44), (392, 44), (392, 78), (428, 78),
                        (428, 44), (435, 44), (435, 85), (385, 85)])
    cv2.fillPoly(frame, [concave], dark)
    cv2.rectangle(frame, (517, 48), (549, 76), dark, -1)

    image = cv2.resize(frame, (1280, 480), interpolation=cv2.INTER_NEAREST)
    lane = np.ones(image.shape[:2], dtype=bool)
    lane[:, 1000:] = False
    result = adaptive_threshold_v2(image, lane, return_steps=True)

    ys = np.array([52, 56, 68, 67, 59, 62]) * 2
    xs = np.array([55, 118, 200, 304, 390, 532]) * 2
    assert result.mask.dtype == bool
    assert result.mask.shape == lane.shape
    assert result.info["n_kept"] == 1
    assert result.steps["bounding_boxes"].any()
    np.testing.assert_array_equal(result.steps["post_close"][ys, xs], [True] * 5 + [False])
    np.testing.assert_array_equal(result.mask[ys, xs], [True] + [False] * 5)
    assert not (result.mask & ~lane).any()
    assert adaptive_threshold_v2(image, lane, min_solidity=0)[ys[4], xs[4]]
    np.testing.assert_array_equal(result.mask, BASELINES["B6_adaptive_threshold_v2"](image, lane))
