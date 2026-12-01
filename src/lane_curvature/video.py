"""Camera-adaptive, temporally associated lane search for contiguous video."""

from collections import deque
import cv2
import numpy as np

from .features import ROWS, SEARCH_ROWS, WIDE_ROWS, _ridge_response, paint_response
from .proposed import GeometryPrior, PConfig, camera_geometry, proposed, search, select


VIDEO_CONFIG = PConfig(bend_limit=16, pair_weight=.14, bend_penalty=.055, near_weight=0.)


class VideoLaneTracker:
    """Use short-term lane geometry to avoid switching to adjacent markings."""

    def __init__(self):
        self.calibration = deque(maxlen=15)
        self.previous = None
        self.thumbnail = None
        self.weak_frames = 0

    def update(self, image, observed, baseline):
        thumbnail = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (64, 36),
                               interpolation=cv2.INTER_AREA)
        if self.thumbnail is not None and cv2.absdiff(thumbnail, self.thumbnail).mean() > 35:
            self.calibration.clear()
            self.previous = None
            self.weak_frames = 0
        self.thumbnail = thumbnail
        geometry = camera_geometry(observed, baseline)
        if geometry is not None:
            self.calibration.append(geometry)

        if self.calibration:
            width, center = np.median(np.asarray(self.calibration), axis=0)
            slope = (width[-1] - width[0]) / (ROWS[-1] - ROWS[0])
            vanishing_row = ROWS[0] - width[0] / max(slope, .5)
            first_row = int(np.clip(vanishing_row + 16, WIDE_ROWS[0], 235))
            prior = GeometryPrior(width, center, self.previous if self.weak_frames < 4 else None)
            decision = select(search(observed, VIDEO_CONFIG.bend_limit, first_row=first_row),
                              VIDEO_CONFIG, prior=prior)
        else:
            # No reliable estimate of the camera geometry yet.
            decision = proposed(observed)

        lanes = _align_visible_paint(image, decision.x)
        confidence = _visible_support(observed, lanes)
        if self.previous is not None:
            if confidence < 4:
                self.weak_frames += 1
                if self.weak_frames <= 4:
                    return self.previous.copy()
                self.previous = None
            else:
                self.weak_frames = 0
        if self.previous is None:
            self.previous = lanes.copy()
        else:
            gain = .42 if confidence >= 8 else .25
            self.previous = self.previous + gain * (lanes - self.previous)
        return self.previous.copy()

def _visible_support(observed, lanes):
    rows = np.flatnonzero(SEARCH_ROWS)[None, :, None]
    positions = np.rint(lanes[:, SEARCH_ROWS]).astype(int)
    columns = np.clip(positions[:, :, None] + np.arange(-4, 5), 0, observed.ridge.shape[1] - 1)
    return int((observed.ridge[rows, columns] >= 6).any(axis=-1).sum(axis=1).min())


def _align_visible_paint(image, lanes):
    """Adjust near-end slopes only when corroborated by several paint rows."""
    tail = ROWS >= 265
    evidence = _ridge_response(image, ROWS[tail], 1.)
    paint = paint_response(image, ROWS[tail], evidence) > 0
    offsets = np.arange(-22, 23, 2)
    # Changes only the linear component. Two adjusted sides still share bend.
    lever = (ROWS - 240) / (ROWS[-1] - 240)
    candidates = lanes[:, None, :] + offsets[None, :, None] * lever
    centers = np.rint(candidates[:, :, tail]).astype(int)
    columns = np.clip(centers[:, :, :, None] + np.arange(-2, 3), 0, image.shape[1] - 1)
    values = evidence[np.arange(tail.sum())[None, None, :, None], columns]
    valid = paint[np.arange(tail.sum())[None, None, :, None], columns]
    votes = np.where(valid, np.minimum(values / 18., 1.), 0.).max(axis=-1)
    support = (votes > 0).sum(axis=-1)
    score = votes.sum(axis=-1) - .035 * np.abs(offsets)
    best = score.argmax(axis=1)
    refined = lanes.copy()
    middle = len(offsets) // 2
    for side, index in enumerate(best):
        if support[side, index] >= 4 and score[side, index] > score[side, middle] + .8:
            refined[side] = candidates[side, index]
    if (refined[1] - refined[0]).min() >= 3 and (refined >= 0).all() and (refined < image.shape[1]).all():
        return refined
    return lanes
