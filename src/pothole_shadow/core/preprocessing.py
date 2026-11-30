"""Prepare grayscale images and road regions for segmentation."""

from collections.abc import Iterable, Iterator, Sequence
from numbers import Integral
from typing import Literal

import cv2
import numpy as np

from .postprocess import as_bool


RegionMode = Literal["lane", "boxes"]


def _road_mask(image_rgb: np.ndarray, lane_mask: np.ndarray) -> np.ndarray:
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError("image_rgb phải có dạng (H, W, 3)")
    road = as_bool(lane_mask)
    if road.shape != image_rgb.shape[:2]:
        raise ValueError("lane_mask phải cùng kích thước với ảnh")
    return road


def preprocess_gray(
    image_rgb: np.ndarray, lane_mask: np.ndarray, blur_ksize: int = 5
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return grayscale, Gaussian-smoothed grayscale and a Boolean road mask."""
    road = _road_mask(image_rgb, lane_mask)
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (blur_ksize, blur_ksize), 0) if blur_ksize > 1 else gray.copy()
    return gray, blurred, road


def processing_regions(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    *,
    mode: RegionMode = "lane",
    boxes: Iterable[Sequence[int]] | None = None,
) -> Iterator[np.ndarray]:
    """Yield full-image masks for the lane or for each box intersected with the lane."""
    for crop, clipped_road in processing_crops(image_rgb, lane_mask, mode=mode, boxes=boxes):
        if mode == "lane":
            yield clipped_road
            continue
        region = np.zeros(image_rgb.shape[:2], dtype=bool)
        region[crop] = clipped_road
        yield region


def processing_crops(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    *,
    mode: RegionMode = "lane",
    boxes: Iterable[Sequence[int]] | None = None,
) -> Iterator[tuple[tuple[slice, slice], np.ndarray]]:
    """Yield clipped image slices and their corresponding road masks."""
    road = _road_mask(image_rgb, lane_mask)
    if mode == "lane":
        yield np.s_[:, :], road
        return
    if mode != "boxes":
        raise ValueError("mode phải là 'lane' hoặc 'boxes'")
    if boxes is None:
        raise ValueError("Cần truyền boxes khi mode='boxes'")

    height, width = road.shape
    for box in boxes:
        if len(box) != 4 or any(not isinstance(value, Integral) or isinstance(value, bool) for value in box):
            raise ValueError("Mỗi box phải gồm bốn số nguyên [x, y, rộng, cao]")
        x, y, w, h = map(int, box)
        if w <= 0 or h <= 0:
            raise ValueError("Chiều rộng và chiều cao của box phải lớn hơn 0")
        left, top = max(0, x), max(0, y)
        right, bottom = min(width, x + w), min(height, y + h)
        if left >= right or top >= bottom:
            continue
        crop = np.s_[top:bottom, left:right]
        if not road[crop].any():
            continue
        yield crop, road[crop]
