import cv2
import numpy as np

from pothole_shadow.baselines import jakstys_baseline
from pothole_shadow.baselines.jakstys import _closed_path


def test_closed_path_connects_all_rays_and_returns_to_start():
    groups = [
        np.array([(4, 0, 1), (1, 0, 20)]),
        np.array([(0, 4, 1), (0, 1, 20)]),
        np.array([(-4, 0, 1), (-1, 0, 20)]),
        np.array([(0, -4, 1), (0, -1, 20)]),
    ]
    path = _closed_path(groups, center=(0, 0))
    np.testing.assert_array_equal(path, np.array([(4, 0), (0, 4), (-4, 0), (0, -4)]))


def test_boxes_restore_contours_in_source_coordinates_and_clip_to_lane():
    gt = np.zeros((100, 140), dtype=np.uint8)
    cv2.ellipse(gt, (45, 40), (18, 9), 0, 0, 360, 1, -1)
    cv2.ellipse(gt, (99, 66), (14, 7), 0, 0, 360, 1, -1)
    image = np.full((*gt.shape, 3), 180, dtype=np.uint8)
    image[gt > 0] = 55
    road = np.ones_like(gt, dtype=bool)
    road[37:44, 25:29] = False
    boxes = [[19, 23, 53, 35], [77, 52, 45, 29]]

    result = jakstys_baseline(image, road, mode="boxes", boxes=boxes, return_steps=True)
    expected = (gt > 0) & road
    assert (result.mask & expected).sum() / (result.mask | expected).sum() > 0.8
    assert not (result.mask & ~road).any()
    assert result.steps["box_1_center"][40, 45]
    assert result.steps["box_2_center"][66, 99]
    np.testing.assert_array_equal(result.mask, jakstys_baseline(image, road, mode="boxes", boxes=boxes))


def test_blank_crop_and_missing_boxes_return_empty_masks():
    image = np.full((30, 40, 3), 130, dtype=np.uint8)
    road = np.ones(image.shape[:2], dtype=bool)
    assert not jakstys_baseline(image, road, mode="boxes", boxes=[[-5, -1, 25, 21]]).any()
    assert not jakstys_baseline(image, road, mode="boxes", boxes=[]).any()
