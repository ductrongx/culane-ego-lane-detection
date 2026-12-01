"""Draw lane predictions at their sampled image rows."""

import cv2
import numpy as np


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
