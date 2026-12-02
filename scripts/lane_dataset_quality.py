"""Screen annotated lanes for visible white or yellow paint."""

import cv2
import numpy as np


TIERS = ("near_straight", "mild_curve", "clear_curve")
NEAR_MAX, MILD_MAX, CLEAR_MIN = 2., 4.5, 8.


def curvature_tier(left: float, right: float) -> str | None:
    weaker, stronger = sorted((abs(left), abs(right)))
    if stronger < NEAR_MAX:
        return TIERS[0]
    if left * right > 0:
        if weaker >= CLEAR_MIN:
            return TIERS[2]
        if (weaker + stronger) / 2 >= NEAR_MAX and stronger <= MILD_MAX:
            return TIERS[1]
    return None


def paint_support(image, rows, truth):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 100), (180, 85, 255)) > 0
    yellow = cv2.inRange(hsv, (12, 65, 90), (45, 255, 255)) > 0
    padded = np.pad(gray, ((0, 0), (6, 6)), mode="edge")
    ridge = gray - np.maximum(padded[:, :-12], padded[:, 12:])
    marked = (white | yellow) & (ridge >= 10)
    support = []
    for lane in truth:
        votes = []
        for row, x in zip(rows, lane):
            col = int(round(x))
            votes.append(marked[row - 1:row + 2, max(0, col - 5):col + 6].any())
        if sum(np.any(group) for group in np.array_split(votes, 3)) < 2:
            return None
        support.append(float(np.mean(votes)))
    return tuple(support)
