"""Follow current-frame lane evidence around motion-propagated curves."""

from functools import lru_cache

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from .features import NEAR_ROWS, ROWS, SEARCH_ROWS, _ridge_response
from .proposed import PConfig, proposed


COUNT = len(ROWS)
ROW_INDEX = np.arange(COUNT)
CURVATURE = np.diff(np.eye(COUNT), n=2, axis=0)
SMOOTHNESS = 16 * (CURVATURE.T @ CURVATURE)
FLOW_OPTIONS = dict(winSize=(17, 17), maxLevel=2)


def _frame_evidence(image, observed):
    ridge = np.vstack((observed.ridge[SEARCH_ROWS], _ridge_response(image, NEAR_ROWS, 1.)))
    hue, saturation, value = cv2.cvtColor(image[ROWS], cv2.COLOR_BGR2HSV).transpose(2, 0, 1)
    yellow = ((hue >= 14) & (hue <= 40) & (saturation >= 68) & (value >= 65))
    color = gaussian_filter1d(yellow.astype(np.float32), 1.2, axis=1)
    return np.minimum(ridge / 23., 1.) * (.65 + .35 * np.maximum(value / 255., color)), color


@lru_cache(maxsize=4)
def _transition(radius):
    offsets = np.arange(-radius, radius + 1)
    step = np.abs(offsets[:, None] - offsets)
    return offsets, np.where(step <= 12, .025 * step + .012 * step**2, np.inf)


def _fit_boundary(signal, reference, radius, *, adaptive=False):
    offsets, transition = _transition(radius)
    cols = np.rint(reference[:, None] + offsets).astype(int)
    valid = (cols >= 0) & (cols < signal.shape[1])
    votes = np.where(valid, signal[ROW_INDEX[:, None], np.clip(cols, 0, signal.shape[1] - 1)], 0.)
    score = votes - .22 * (offsets / radius)**2
    path = np.zeros(len(reference), dtype=int)
    costs = score[0]
    back = np.empty_like(score, dtype=np.int16)
    states = np.arange(len(offsets))
    for row in range(1, COUNT):
        neighbors = costs[:, None] - transition
        back[row] = neighbors.argmax(axis=0)
        costs = score[row] + neighbors[back[row], states]
    path[-1] = costs.argmax()
    for row in range(COUNT - 1, 0, -1):
        path[row - 1] = back[row, path[row]]
    strength = votes[ROW_INDEX, path]
    weights = np.where(strength >= .24, strength, 0.)
    measured = cols[ROW_INDEX, path]
    # Anchor unsupported sections to the motion-propagated boundary.
    anchor = .115 + .45 * (weights == 0)
    smoothness = SMOOTHNESS
    if adaptive:
        # Relax the shape prior only inside a run of visible paint. A single
        # bright pixel or a gap still carries the original strong prior.
        continuity = np.minimum(np.minimum(weights[:-2], weights[1:-1]), weights[2:])
        far = (ROWS[1:-1] <= 240)
        penalty = 16. - 13. * far * np.clip((continuity - .25) / .30, 0., 1.)
        smoothness = CURVATURE.T @ (penalty[:, None] * CURVATURE)
    fit = np.linalg.solve(smoothness + np.diag(weights + anchor),
                          weights * measured + anchor * reference)
    confidence = weights.sum()
    return fit, confidence


def _propagate(previous, gray, curves, evidence):
    columns = np.clip(np.rint(curves).astype(int), 0, gray.shape[1] - 1)
    origin = np.stack((columns, np.broadcast_to(ROWS, columns.shape)), axis=-1).astype(np.float32)
    points = origin.reshape(-1, 1, 2)
    moved, present, _ = cv2.calcOpticalFlowPyrLK(previous, gray, points, None, **FLOW_OPTIONS)
    if moved is None:
        return curves
    returned, back, _ = cv2.calcOpticalFlowPyrLK(gray, previous, moved, None, **FLOW_OPTIONS)
    if returned is None:
        return curves
    valid = (present[:, 0] & back[:, 0]).reshape(columns.shape).astype(bool)
    valid &= (np.linalg.norm(returned - points, axis=2) < 1.5).reshape(columns.shape)
    valid &= evidence[ROW_INDEX, columns] >= .21
    result = curves.copy()
    for side, (lane, target, good) in enumerate(zip(curves, moved.reshape(origin.shape), valid)):
        locations = target[good]
        if len(locations) < 4:
            continue
        y = locations[:, 1]
        inside = (y >= ROWS[0]) & (y <= ROWS[-1])
        if inside.sum() < 4:
            continue
        y = y[inside]
        shift = locations[inside, 0] - np.interp(y, ROWS, lane)
        median = np.median(shift)
        inliers = np.abs(shift - median) < 4.5
        if inliers.sum() >= 4 and np.ptp(y[inliers]) >= 25:
            correction = np.polynomial.polynomial.polyfit((y[inliers] - 270) / 50, shift[inliers], 1)
            median = np.polynomial.polynomial.polyval((ROWS - 270) / 50, correction)
        result[side] += np.clip(median, -9., 9.)
    return result


def _valid_pair(curves, width):
    return (np.isfinite(curves).all() and (curves >= 0).all() and (curves < width).all()
            and (curves[1, 3:] - curves[0, 3:] >= 8).all())


def _yellow_center(color):
    """Prefer the middle of a narrow paint band when the ridge is saturated."""
    mask = color >= .60
    columns = np.arange(mask.shape[1])
    before = np.maximum.accumulate(np.where(mask, -1, columns), axis=1)
    after = np.minimum.accumulate(np.where(mask, mask.shape[1], columns)[:, ::-1], axis=1)[:, ::-1]
    width = after - before - 1
    distance = np.minimum(columns - before, after - columns)
    valid = mask & (width >= 3) & (width <= 24)
    return np.where(valid, 2 * distance / np.maximum(width + 1, 1), 0.)


def _tracks_yellow(curve, yellow, evidence):
    columns = np.rint(curve).astype(int)[:, None] + np.arange(-2, 3)
    columns = np.clip(columns, 0, yellow.shape[1] - 1)
    rows = ROW_INDEX[:, None]
    return ((yellow[rows, columns] >= .60) & (evidence[rows, columns] >= .28)).any(axis=1).sum() >= 5


def _yellow_recovery(image, current):
    """Find a distributed yellow divider outside the local tracking window."""
    first = 235
    hsv = cv2.cvtColor(image[first:ROWS[-1] + 1], cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (12, 55, 62), (45, 255, 255))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    # A well-supported current divider needs no global recovery.
    cols = np.rint(current[ROWS >= first]).astype(int)[:, None] + np.arange(-6, 7)
    hits = mask[(ROWS[ROWS >= first] - first)[:, None], np.clip(cols, 0, image.shape[1] - 1)]
    if hits.any(axis=1).sum() >= 6:
        return None
    _, labels, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    candidates = []
    for component, (x, y, width, height, area) in enumerate(stats[1:], 1):
        if height < 23 or y + height < 52 or area < 85 or width < 12:
            continue
        vertical, horizontal = np.where((labels[y:y + height, x:x + width] == component)
                                       & (mask[y:y + height, x:x + width] > 0))
        row, start, count = np.unique(vertical, return_index=True, return_counts=True)
        keep = (count >= 2) & (count <= 28)
        if keep.sum() < 20 or np.ptp(row[keep]) < 22:
            continue
        y_pixels = first + y + row[keep]
        measures = horizontal[start[keep] + (count[keep] * .65).astype(int)] + x
        scale = (y_pixels - 280) / 45
        model = np.column_stack((np.ones(len(scale)), scale, scale**2))
        fit = np.linalg.solve(model.T @ model + np.diag([0., .03, 1.]), model.T @ measures)
        residual = np.abs(model @ fit - measures)
        if np.quantile(residual, .8) > 5.5 or fit[1] > -8. or fit[1] < -150.:
            continue
        prediction = np.polynomial.polynomial.polyval((ROWS - 280) / 45, fit)
        if not 20 <= prediction[-1] <= 420:
            continue
        quality = keep.sum() + .03 * measures.mean() - 2. * residual.mean()
        candidates.append((quality, prediction))
    if not candidates:
        return None
    curve = max(candidates, key=lambda item: item[0])[1]
    if np.median(np.abs(curve[ROWS >= 270] - current[ROWS >= 270])) < 25:
        return None
    return np.clip(curve, 0, image.shape[1] - 1.)


class PaintLaneTracker:
    """Track both markings independently and recover on new visible evidence."""

    def __init__(self, *, recover_yellow=True, config=PConfig(), adaptive=True):
        self.previous = None
        self.gray = None
        self.evidence = None
        self.width = None
        self.recover_yellow = recover_yellow
        self.pending = None
        self.config = config
        self.adaptive = adaptive
        self.yellow_history = 0

    def update(self, image, observed, baseline):
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        evidence, yellow = _frame_evidence(image, observed)
        if self.gray is not None and cv2.absdiff(gray, self.gray)[::6, ::6].mean() > 38:
            self.previous = None
            self.pending = None
            self.yellow_history = 0
        if self.previous is None:
            seed = proposed(observed, self.config).x
            self.width = np.maximum(seed[1] - seed[0], 15.)
        else:
            seed = _propagate(self.gray, gray, self.previous, self.evidence)
        left = np.minimum(evidence * (1 + .5 * yellow) + .28 * yellow, 1.)
        if self.adaptive:
            left += .20 * _yellow_center(yellow) * np.minimum(evidence / .40, 1.)
        left[ROWS >= 300, image.shape[1] // 2:] *= .10
        lane, confidence = _fit_boundary(left, seed[0], 29, adaptive=self.adaptive)
        if np.isfinite(baseline[0]).all():
            candidate, score = _fit_boundary(left, baseline[0], 26, adaptive=self.adaptive)
            if score > confidence + 1.7 and candidate[-2] < image.shape[1] / 2:
                lane, confidence = candidate, score
        if self.adaptive:
            seen_yellow = _tracks_yellow(lane, yellow, evidence)
            self.yellow_history = int(np.clip(self.yellow_history + (4 if seen_yellow else -1), 0, 45))
        if self.recover_yellow and (not self.adaptive or self.yellow_history >= 8):
            recovered = _yellow_recovery(image, lane)
            if recovered is not None and self.pending is not None:
                tail = ROWS >= 270
                if np.median(np.abs(recovered[tail] - self.pending[tail])) < 16:
                    delta = np.clip(recovered - lane, -220., 220.)
                    seed = seed.copy()
                    seed[1] = np.clip(seed[1] + delta, 0, image.shape[1] - 1.)
                    lane, confidence = _fit_boundary(np.minimum(evidence + .50 * yellow, 1.), recovered, 16,
                                                     adaptive=self.adaptive)
            self.pending = recovered
        else:
            self.pending = None
        expected = lane + self.width
        # A bright roadside rail is often locally continuous. Downweight it
        # when taking that edge requires an implausible change in lane width.
        x = np.arange(image.shape[1])
        tolerance = 13 + .20 * self.width
        width_gain = np.exp(-.5 * ((x[None, :] - expected[:, None]) / tolerance[:, None])**2)
        right = evidence * (1 - .65 * yellow)
        predicted = np.clip(seed[1], expected - tolerance, expected + tolerance)
        right_lane, score = _fit_boundary(right * width_gain, predicted, 32, adaptive=self.adaptive)
        middle, middle_score = _fit_boundary(right * width_gain, expected, 40, adaptive=self.adaptive)
        if middle_score > score + 1.2:
            right_lane, score = middle, middle_score
        if score < 11:
            narrow = lane + .76 * self.width
            narrow_gain = np.exp(-.5 * ((x[None, :] - narrow[:, None]) / tolerance[:, None])**2)
            alternate, alternate_score = _fit_boundary(right * narrow_gain, narrow, 36, adaptive=self.adaptive)
            if alternate_score > score + 1.8:
                right_lane, score = alternate, alternate_score
        curves = np.stack((lane, right_lane))
        if not _valid_pair(curves, image.shape[1]):
            curves = self.previous if self.previous is not None else seed
        elif min(score, confidence) >= 9:
            error = np.clip(curves[1] - curves[0] - self.width, -.20 * self.width, .20 * self.width)
            self.width += .06 * error
        self.previous = curves
        self.gray, self.evidence = gray, evidence
        visible = curves.copy()
        # A bend can move the visible horizon inside the fixed scoring rows.
        # Keep the internal estimate for flow, but end display before crossing.
        overlaps = np.flatnonzero(visible[1] - visible[0] < 4)
        if overlaps.size:
            visible[:, :overlaps[-1] + 1] = np.nan
        return visible
