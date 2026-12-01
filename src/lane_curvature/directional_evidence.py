"""Measure how well nearby paint edges agree with a curve's local tangent."""

import cv2
import numpy as np
from scipy.ndimage import maximum_filter1d

from .features import NEAR_ROWS, ROWS, SIZE, WIDE_ROWS


def tangent_field(image, rows=None):
    if rows is None:
        rows = np.r_[WIDE_ROWS, NEAR_ROWS]
    first = rows[0] - 10
    gray = cv2.cvtColor(image[first:rows[-1] + 11], cv2.COLOR_BGR2GRAY).astype(np.float32)
    gray = cv2.GaussianBlur(gray, (5, 5), .85)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, scale=.125)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, scale=.125)
    components = cv2.GaussianBlur(cv2.merge((gx * gx, gy * gy, gx * gy)), (17, 11), 3., sigmaY=2.)
    xx, yy, xy = components.transpose(2, 0, 1)
    total = xx + yy + 6.
    return np.stack(((xx - yy) / total, -2. * xy / total))[:, rows - first]


def aligned_support(votes, field, columns, slopes, weight):
    """Use a doubled angle so opposing gradient signs represent the same stripe."""
    row = np.arange(len(votes))
    cos2, sin2 = field[:, row, columns]
    squared = slopes * slopes
    alignment = (cos2 * (1. - squared) + sin2 * (2. * slopes)) / (1. + squared)
    return votes[row, columns] * (1. + weight * alignment)


def directional_gain(reference, candidate, evidence, field):
    """Compare oriented support with extra weight on the first and last rows."""
    votes = maximum_filter1d(evidence, 3, axis=1)
    def support(paths):
        columns = np.clip(np.rint(paths).astype(int), 0, SIZE[0] - 1)
        slope = np.gradient(paths, ROWS, axis=1)
        return aligned_support(votes, field, columns, slope, .65)
    delta = support(candidate) - support(reference)
    return np.average(delta, axis=1, weights=np.where((ROWS <= 235) | (ROWS >= 290), 1.4, 1.))
