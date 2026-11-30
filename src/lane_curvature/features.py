"""Image-only evidence and guide lines for both ego-lane boundaries."""

from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d


SIZE = (640, 360)
ROWS = np.arange(215, 321, 5)
T = np.linspace(-1, 1, len(ROWS))
BLOCKS = np.arange(len(ROWS)) // 3
SEARCH_ROWS = ROWS <= 270


@dataclass(frozen=True)
class LanePoints:
    rows: np.ndarray
    x: np.ndarray
    weights: np.ndarray


@dataclass(frozen=True)
class Observations:
    ridge: np.ndarray
    guides: np.ndarray
    points: tuple[LanePoints, LanePoints]


def resize_image(image: np.ndarray) -> np.ndarray:
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8 or not image.size:
        raise ValueError("Expected a non-empty uint8 BGR image")
    if image.shape[:2] == SIZE[::-1]:
        return image
    return cv2.resize(image, SIZE, interpolation=cv2.INTER_AREA)


def ridge_response(image: np.ndarray, scale: float = 1.0) -> np.ndarray:
    """Return one ridge-response row per evaluation row, across the full image width."""
    image = resize_image(image)
    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32), (3, 3), .65)[ROWS]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[ROWS]
    yellow = cv2.inRange(hsv, (12, 60, 80), (45, 255, 255)) > 0
    white = cv2.inRange(hsv, (0, 0, 75), (180, 85, 255)) > 0
    response = np.zeros_like(gray)
    for distance in {max(1, round(scale * value)) for value in (2, 4, 7, 10)}:
        padded = np.pad(gray, ((0, 0), (distance, distance)), mode="edge")
        contrast = gray - np.maximum(padded[:, :-2 * distance], padded[:, 2 * distance:])
        np.maximum(response, contrast, out=response)
    # Lower rows often contain the vehicle hood. Fit and score the same rows for
    # every method, but suppress image evidence in that region.
    response[~SEARCH_ROWS] = 0
    return gaussian_filter1d(response * (white | yellow), 1.0, axis=1)


@lru_cache(maxsize=1)
def _guide_grids():
    grids = []
    for near, far, direction, expected in (
        (np.arange(40, 310, 4), np.arange(170, 371, 4), -1, 172),
        (np.arange(330, 606, 4), np.arange(270, 471, 4), 1, 471),
    ):
        near_x, far_x = np.meshgrid(near, far)
        displacement = direction * (near_x - far_x)
        valid = (displacement >= 20) & (displacement <= 270)
        near_x, far_x = near_x[valid], far_x[valid]
        paths = far_x[:, None] + (near_x - far_x)[:, None] * (T + 1) / 2
        prior = .85 + .15 * np.exp(-np.square((near_x - expected) / 105))
        grids.append((paths, paths.round().astype(np.int32), prior))
    return grids


def observe(image: np.ndarray, *, ridge_scale: float = 1.0) -> Observations:
    """Find the same guide and candidate points used by B0, B1 and P."""
    ridge = ridge_response(image, ridge_scale)
    nearby = cv2.dilate(ridge, np.ones((1, 9), np.uint8))
    row_indices = np.arange(len(ROWS))
    guides, points = [], []
    for paths, columns, prior in _guide_grids():
        votes = np.clip(nearby[row_indices[SEARCH_ROWS], columns[:, SEARCH_ROWS]], 0, 25).mean(axis=1) * prior
        guide = paths[np.argmax(votes)]
        indices, positions, strengths = [], [], []
        for row, center in enumerate(guide.round().astype(int)):
            xs = np.arange(max(0, center - 13), min(SIZE[0], center + 14))
            signal = ridge[row, xs]
            preference = .72 + .28 * np.exp(-np.square((xs - center) / 8))
            peak = int(np.argmax(signal * preference))
            if signal[peak] >= 6:
                indices.append(row)
                positions.append(xs[peak])
                strengths.append(np.clip(signal[peak] / 14, .4, 2))
        guides.append(guide)
        points.append(LanePoints(np.array(indices, dtype=int), np.array(positions), np.array(strengths)))
    return Observations(ridge, np.array(guides), tuple(points))
