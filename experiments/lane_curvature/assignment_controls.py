"""Evidence checks and paired curvature interventions for the lane experiments."""

import cv2
import numpy as np

from shared import observe_sample
from lane_curvature.features import BLOCKS, ROWS, SEARCH_ROWS, SIZE, T, WIDE_ROWS


FAILURE_ACC = .75
PIXEL_TOLERANCE = 5
LEVELS = (0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56)
ACC_FLOOR = .75
BASE_CLIPS = 20
MIN_VISIBLE_POINTS = 9


def measure_input(sample, observed):
    rows = np.arange(len(ROWS)) if sample.row_transform is not None else np.flatnonzero(SEARCH_ROWS)
    centers = np.rint(sample.truth[:, rows]).astype(int)
    cols = np.clip(centers[:, :, None] + np.arange(-4, 5), 0, observed.ridge.shape[1] - 1)
    support = (observed.ridge[rows[None, :, None], cols] >= 6).any(axis=2)
    bands = np.stack([support[:, BLOCKS[rows] == band].any(axis=1)
                      for band in np.unique(BLOCKS[rows])], axis=1)
    points = [np.abs(lane.x - truth[lane.rows]) <= PIXEL_TOLERANCE
              for lane, truth in zip(observed.points, sample.truth)]
    counts = support.sum(axis=1)
    return dict(source=sample.source, clip=sample.clip, tier=sample.tier,
                source_category=sample.source_category, visibility=sample.visibility,
                left_support_rows=counts[0], right_support_rows=counts[1],
                min_support_rows=counts.min(), min_support_bands=bands.sum(axis=1).min(),
                left_inliers=points[0].sum(), right_inliers=points[1].sum(),
                min_candidate_inliers=min(side.sum() for side in points),
                min_candidate_precision=min(side.sum() / max(1, side.size) for side in points))


def select_base_frames(samples, *, min_visible_points=MIN_VISIBLE_POINTS):
    selected = {}
    eligible = sorted((sample for sample in samples if sample.tier == "near_straight"),
                      key=lambda sample: (-sample.min_paint, sample.source))
    for sample in eligible:
        if sample.clip in selected:
            continue
        observed = observe_sample(sample)
        support = [np.count_nonzero(np.abs(lane.x - truth[lane.rows]) <= PIXEL_TOLERANCE)
                   for lane, truth in zip(observed.points, sample.truth)]
        if min(support) >= min_visible_points:
            selected[sample.clip] = sample
        if len(selected) == BASE_CLIPS:
            break
    return list(selected.values())


def impose_bend(image, truth, level):
    slope = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    signed = -level if slope < 0 else level
    cols, rows = np.meshgrid(np.arange(SIZE[0], dtype=np.float32), np.arange(SIZE[1], dtype=np.float32))
    image_y = np.clip(rows[:, 0], WIDE_ROWS[0], ROWS[-1])
    image_t = 2 * (image_y - ROWS[0]) / (ROWS[-1] - ROWS[0]) - 1
    shift = signed * (image_t**2 - 1)
    mapped = (cols - shift[:, None]).astype(np.float32)
    warped = cv2.remap(image, mapped, rows, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return warped, truth + signed * (T**2 - 1)


def first_breakpoint(summary, method="P"):
    values = summary[summary.method == method].sort_values("added_sagitta_px")
    levels = list(values.added_sagitta_px)
    below = list(values.acc5 < ACC_FLOOR)
    return next((int(levels[i]) for i in range(len(levels) - 1) if below[i] and below[i + 1]), None)
