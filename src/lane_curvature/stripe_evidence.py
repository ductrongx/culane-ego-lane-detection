"""Localize the centers of narrow, bright paint bands before pairing lanes."""

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from .features import NEAR_ROWS, WIDE_ROWS


def stripe_centers(image, rows=None):
    if rows is None:
        rows = np.r_[WIDE_ROWS, NEAR_ROWS]
    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (3, 3), .65)[rows]
    contrast = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, np.ones((1, 21), np.uint8))
    hue, sat, value = cv2.cvtColor(image[rows], cv2.COLOR_BGR2HSV).transpose(2, 0, 1)
    white = (sat < 90) & (value >= 75)
    yellow = (hue >= 12) & (hue <= 45) & (sat >= 62) & (value >= 75)
    paint = ((white | yellow) & (contrast >= 8)).astype(np.int8)
    response = np.zeros(paint.shape, dtype=np.float32)
    changes = np.diff(paint, axis=1, prepend=0, append=0)
    for i, edges in enumerate(changes):
        starts = np.flatnonzero(edges == 1)
        ends = np.flatnonzero(edges == -1)
        for start, end in zip(starts, ends):
            if 2 <= end - start <= 20:
                band = contrast[i, start:end]
                center = int(np.rint(start + np.average(np.arange(len(band)), weights=band)))
                response[i, center] = min(65., 2.1 * float(np.percentile(band, 75)))
    return gaussian_filter1d(response, 1.15, axis=1)
