"""Draw lane predictions at their sampled image rows."""

import cv2
import numpy as np


DISPLAY_ROWS = np.arange(150, 356, 5)


def draw_lanes(image, rows, lanes, color):
    result = image.copy()
    for lane in lanes:
        # Leave gaps where the detector had no prediction.
        indices = np.flatnonzero(np.isfinite(lane))
        runs = np.split(indices, np.flatnonzero(np.diff(indices) != 1) + 1)
        for run in runs:
            if len(run) >= 2:
                points = np.rint(np.column_stack((lane[run], rows[run]))).astype(np.int32)
                cv2.polylines(result, [points], False, (16, 21, 28), 6, cv2.LINE_AA)
                cv2.polylines(result, [points], False, color, 3, cv2.LINE_AA)
    return result


def draw_lanes_extended(image, rows, lanes, color, degree, min_width=8.0):
    """Draw fitted lanes over a longer row range.

    The solid part is the evaluated band ``rows``. Extrapolated parts are
    dashed so the longer view cannot be mistaken for the scored region. For a
    two-lane prediction, drawing stops above the row where the boundaries
    would cross (or become unrealistically narrow).
    """
    result = image.copy()
    coefficients = []
    for lane in lanes:
        finite = np.isfinite(lane) & np.isfinite(rows)
        if finite.sum() < degree + 1:
            return result
        try:
            coefficients.append(np.polyfit(rows[finite], lane[finite], degree))
        except (TypeError, ValueError, np.linalg.LinAlgError):
            return result
    extended = np.asarray([np.polyval(coefficient, DISPLAY_ROWS) for coefficient in coefficients])

    start = 0
    if len(extended) == 2:
        widths = extended[1] - extended[0]
        bad = ~np.isfinite(widths) | (widths < min_width)
        if bad.any():
            last_bad = np.flatnonzero(bad)[-1]
            if last_bad < len(bad) - 1:
                start = last_bad + 1

    display_rows = DISPLAY_ROWS[start:]
    for lane in extended:
        points = np.rint(np.column_stack((lane[start:], display_rows))).astype(np.int32)
        inside = (display_rows >= rows[0]) & (display_rows <= rows[-1])

        solid = np.flatnonzero(inside)
        if len(solid) >= 2:
            cv2.polylines(result, [points[solid]], False, (16, 21, 28), 6, cv2.LINE_AA)
            cv2.polylines(result, [points[solid]], False, color, 3, cv2.LINE_AA)

        for segment in (np.flatnonzero(display_rows < rows[0]),
                        np.flatnonzero(display_rows > rows[-1])):
            for first, last in zip(segment[:-1:2], segment[1::2]):
                cv2.line(result, tuple(points[first]), tuple(points[last]), (16, 21, 28), 5, cv2.LINE_AA)
                cv2.line(result, tuple(points[first]), tuple(points[last]), color, 2, cv2.LINE_AA)
    return result
