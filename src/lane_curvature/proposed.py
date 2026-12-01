"""Joint single-frame search for the two boundaries of the current lane."""

from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
from scipy.ndimage import maximum_filter1d

from .baselines import b0, robust_fit
from .curve_path import path_evidence, select_paths
from .directional_evidence import aligned_support, directional_gain, tangent_field
from .far_curve import refine_far
from .features import BLOCKS, NEAR_ROWS, ROWS, SEARCH_ROWS, SIZE, T, WIDE_ROWS, Observations
from .stripe_evidence import stripe_centers


BEND_STEP = 4
PAIR_CANDIDATES = 24
ANCHORS = np.array([0, 11, 21])
WIDTH_MEAN = np.array([88., 188., 280.])
WIDTH_SCALE = np.array([32., 55., 82.])
CENTER_MEAN = np.array([326., 333., 340.])
CENTER_SCALE = np.array([33., 49., 66.])
CENTER_T = T**2 - 1
MAX_BEND = 40
FAN_ROW = 168
FAN_RESIDUAL_SCALE = 14.


@dataclass(frozen=True)
class PConfig:
    bend_limit: int = 16
    pair_weight: float = .24
    bend_penalty: float = .18
    near_weight: float = .12
    wide_search: bool = False
    curve_limit: int = 24
    curve_penalty: float = .015
    curve_margin: float = 0.
    fan_weight: float = .12
    paint_mix: float = .25
    verify_pair: bool = True
    verification_margin: float = 0.
    verification_near_gain: float = 0.
    verification_max_offset: float = 12.
    stripe_mix: float = 1.
    stripe_near_weight: float = .28
    stripe_margin: float = .01
    direction_weight: float = .40
    direction_margin: float = .050
    far_join: int = 240
    far_margin: float = .50

    def __post_init__(self):
        if (any(not 0 <= limit <= MAX_BEND or limit % BEND_STEP
                for limit in (self.bend_limit, self.curve_limit))
                or not np.isfinite([self.pair_weight, self.bend_penalty, self.near_weight]).all()
                or not np.isfinite([self.curve_penalty, self.curve_margin, self.fan_weight]).all()
                or min(self.curve_penalty, self.curve_margin, self.fan_weight) < 0
                or not 0. <= self.paint_mix <= 1.
                or not 0. <= self.stripe_mix <= 1.
                or not np.isfinite([self.stripe_near_weight, self.stripe_margin]).all()
                or min(self.stripe_near_weight, self.stripe_margin) < 0
                or not 0. <= self.direction_weight <= 1.
                or not np.isfinite(self.direction_margin) or self.direction_margin < 0
                or self.far_join not in (0, 240, 250, 260, 270)
                or not np.isfinite(self.far_margin) or self.far_margin < 0
                or not np.isfinite([self.verification_margin, self.verification_near_gain,
                                     self.verification_max_offset]).all()
                or min(self.verification_margin, self.verification_near_gain, self.verification_max_offset) < 0
                or min(self.pair_weight, self.bend_penalty, self.near_weight) < 0):
            raise ValueError("Bend limit must be a nonnegative multiple of 4. Penalties must be finite and nonnegative.")


ENDPOINT_CONFIG = PConfig(bend_limit=16, pair_weight=.12, bend_penalty=.18, near_weight=.12,
                          wide_search=False, curve_limit=0, curve_penalty=0., curve_margin=0.,
                          fan_weight=0., paint_mix=0., verify_pair=False, stripe_mix=0., direction_weight=0., far_join=0)


@dataclass(frozen=True)
class Selection:
    model: str
    x: np.ndarray
    coarse: np.ndarray
    bend: float
    pair_verified: bool = False
    stripe_verified: bool = False
    direction_verified: bool = False
    far_corrected: bool = False


@dataclass(frozen=True)
class Hypotheses:
    bends: np.ndarray
    paths: np.ndarray
    support: np.ndarray
    ridge: np.ndarray
    t: np.ndarray
    near_paint: np.ndarray | None


@dataclass(frozen=True)
class GeometryPrior:
    width: np.ndarray
    center: np.ndarray
    previous: np.ndarray | None
    minimum_width: float = 3.


@lru_cache(maxsize=2)
def _grid(wide):
    bends = np.arange(-MAX_BEND, MAX_BEND + 1, BEND_STEP)
    rows = WIDE_ROWS if wide else ROWS[SEARCH_ROWS]
    t = 2 * (rows - ROWS[0]) / (ROWS[-1] - ROWS[0]) - 1
    sides = []
    for bottom, top in ((np.arange(24, 329, 4), np.arange(196, 357, 4)),
                        (np.arange(320, 621, 4), np.arange(300, 481, 4))):
        start, end = np.meshgrid(top, bottom)
        keep = np.abs(end - start) <= 300
        bottom_index, top_index = np.nonzero(keep)
        start, end = start[keep], end[keep]
        cell = np.full(keep.shape, len(start), dtype=int)
        cell[keep] = np.arange(len(start))
        # Endpoint spacing is 4 px. The 10/7 px suppression window
        # therefore covers five bottom positions and three top positions.
        bottom_delta, top_delta = np.meshgrid(np.arange(-2, 3), np.arange(-1, 2))
        neighbors = cell[np.clip(bottom_index[:, None] + bottom_delta.ravel(), 0, len(bottom) - 1),
                         np.clip(top_index[:, None] + top_delta.ravel(), 0, len(top) - 1)]
        lines = start[:, None] + (end - start)[:, None] * (T + 1) / 2
        paths = (lines[None] + bends[:, None, None] * CENTER_T).astype(np.float32)
        searched = (start[None, :, None] + (end - start)[None, :, None] * (t + 1) / 2
                    + bends[:, None, None] * (t**2 - 1))
        valid = (searched >= 0).all(axis=-1) & (searched <= SIZE[0] - 1).all(axis=-1)
        indices = np.clip(np.rint(searched), 0, SIZE[0] - 1).astype(np.int16)
        near_indices = np.clip(np.rint(paths[:, :, ~SEARCH_ROWS]), 0, SIZE[0] - 1).astype(np.int16)
        sides.append((paths, indices, valid, neighbors, near_indices))
    return bends, sides, t


def search(observed: Observations, bend_limit=MAX_BEND, *, wide=True, first_row=None,
           near_weight=0., paint_mix=0., orientation=None, direction_weight=0.) -> Hypotheses:
    """Keep the best ridge-supported candidates per signed bend, for both sides."""
    if not 0 <= bend_limit <= MAX_BEND or bend_limit % BEND_STEP:
        raise ValueError("Search supports bend limits from 0 to 40 px in steps of 4.")
    widen = wide and observed.wide_ridge is not None
    bends, sides, t = _grid(widen)
    first = int(np.searchsorted(bends, -bend_limit))
    last = int(np.searchsorted(bends, bend_limit, side="right"))
    keep = slice(first, last)
    ridge = observed.wide_ridge if widen else observed.ridge[SEARCH_ROWS]
    available = WIDE_ROWS if widen else ROWS[SEARCH_ROWS]
    if paint_mix and observed.wide_paint is not None:
        paint = observed.wide_paint if widen else observed.wide_paint[WIDE_ROWS >= ROWS[0]]
        ridge = (1 - paint_mix) * ridge + paint_mix * paint
    active = slice(None) if first_row is None else slice(int(np.searchsorted(available, first_row)), None)
    ridge, t = ridge[active], t[active]
    if not len(ridge):
        raise ValueError("The search must include at least one row of image evidence.")
    rows = np.arange(len(ridge))
    weights = np.where(t < -1., .65, 1.)
    # A narrow maximum window absorbs grid quantization. Capping keeps one
    # bright edge from dominating evidence gathered across the whole segment.
    votes = np.clip(maximum_filter1d(ridge, 5, axis=1) / 22, 0., 1.)
    near = observed.near_paint if near_weight else None
    field = None if orientation is None else orientation[:, WIDE_ROWS.searchsorted(available)[active]]
    if near is not None:
        close_votes = np.clip(maximum_filter1d(near, 7, axis=1) / 20, 0., 1.)
    paths, supports = [], []
    for side_paths, indices, valid, neighbors, near_indices in sides:
        candidates = side_paths[keep]
        columns = indices[keep, :, active]
        support = votes[rows, columns]
        if field is not None:
            span = ROWS[-1] - ROWS[0]
            slope = (candidates[:, :, -1] - candidates[:, :, 0])[:, :, None] / span
            slope = slope + 4. * bends[keep, None, None] / span * t
            support = aligned_support(votes, field, columns, slope.astype(np.float32), direction_weight)
        strength = np.average(support, axis=-1, weights=weights)
        if near is not None:
            corroboration = close_votes[np.arange(len(NEAR_ROWS)), near_indices[keep]]
            hits = corroboration > 0
            supported = (hits.sum(axis=-1) >= 4) & (hits[:, :, :4].sum(axis=-1) >= 2)
            strength += near_weight * corroboration.mean(axis=-1) * supported
        strength[~valid[keep]] = -np.inf
        # Keep distinct bottom positions, so a bright adjacent boundary
        # cannot crowd all alternatives out of the shortlist.
        for_selection = np.pad(strength, ((0, 0), (0, 1)), constant_values=-np.inf)
        best = []
        bend_rows = np.arange(len(candidates))
        for _ in range(PAIR_CANDIDATES):
            index = np.argmax(for_selection[:, :-1], axis=1)
            best.append(index)
            for_selection[bend_rows[:, None], neighbors[index]] = -np.inf
        best = np.stack(best, axis=1)
        paths.append(candidates[np.arange(len(best))[:, None], best])
        supports.append(np.take_along_axis(strength, best, axis=1))
    return Hypotheses(bends[keep], np.stack(paths, axis=1), np.stack(supports, axis=1), ridge, t, near)


def _refine(coarse, ridge, t, bend, limit, minimum_width, near=None, near_weight=0., subpixel=False):
    """Snap to nearby ridges and fit a shared bend regularized toward the vote."""
    count = len(ridge)
    if near is not None:
        ridge = np.vstack((ridge, near))
        t = np.r_[t, T[~SEARCH_ROWS]]
    rows = np.arange(len(ridge))
    endpoints = coarse[:, [0, -1]]
    predicted = endpoints[:, :1] + (endpoints[:, 1:] - endpoints[:, :1]) * (t + 1)/2 + bend*(t**2 - 1)
    centers = np.rint(predicted).astype(int)
    cols = np.clip(centers[:, :, None] + np.arange(-5, 6), 0, SIZE[0] - 1)
    response = ridge[rows[None, :, None], cols]
    best = (response * np.exp(-.5 * ((cols - predicted[:, :, None]) / 3.)**2)).argmax(axis=2)
    x = np.take_along_axis(cols, best[:, :, None], axis=2).squeeze(2)
    weight = np.take_along_axis(response, best[:, :, None], axis=2).squeeze(2)
    if subpixel:
        before = ridge[rows[None, :], np.maximum(x - 1, 0)]
        after = ridge[rows[None, :], np.minimum(x + 1, SIZE[0] - 1)]
        curvature = before + after - 2 * weight
        peak = (weight > before) & (weight > after)
        offset = np.divide(.5 * (before - after), curvature, out=np.zeros_like(curvature), where=peak)
        x = x + np.clip(offset, -.5, .5)
    keep = weight >= 5.
    if near is not None:
        tail = keep[:, count:]
        tail &= ((tail.sum(axis=1) >= 4) & (tail[:, :4].sum(axis=1) >= 2))[:, None]
    row_weight = np.where(t < -1., .65, 1.)
    row_weight[count:] = near_weight * 3
    if any(np.unique(rows[side] // 3).size < 2 for side in keep):
        return coarse, float(bend)

    # Eliminate each side's free offset/slope before estimating bend. This
    # measures how much curvature the observed rows actually identify.
    basis = np.column_stack((np.ones(len(T)), T))
    observed_basis = np.column_stack((np.ones(len(t)), t))
    matrices, values, weights, directions = [], [], [], []
    for i, side in enumerate(keep):
        selected = rows[side]
        linear = observed_basis[selected]
        shape = t[selected]**2 - 1
        scale = np.sqrt(np.clip(weight[i, side] / 16., .25, 1.5) * row_weight[selected])
        direction = np.linalg.lstsq(linear * scale[:, None], shape * scale, rcond=None)[0]
        directions.append(direction)
        matrix = np.zeros((len(selected), 5))
        matrix[:, 2*i:2*i+2] = linear
        matrix[:, -1] = shape - linear @ direction
        matrices.append(matrix)
        values.append(x[i, side] - bend * shape)
        weights.append(scale**2)
    penalty = np.array([0., 0., 0., 0., .45])
    coefficients = robust_fit(np.vstack(matrices), np.concatenate(values), np.concatenate(weights), 2.5, penalty)
    correction = np.clip(coefficients[-1], max(-4., -limit-bend), min(4., limit-bend))
    fitted = np.array([basis @ coefficients[2*i:2*i+2] + bend*CENTER_T
                       + correction*(CENTER_T - basis @ directions[i]) for i in range(2)])
    if (np.min(fitted[1] - fitted[0]) < minimum_width or np.min(fitted) < 0 or np.max(fitted) >= SIZE[0]):
        return coarse, float(bend)
    return fitted, float(bend + correction)


def select(hypotheses: Hypotheses, config: PConfig, *, refine=True, prior: GeometryPrior | None = None,
           subpixel=False) -> Selection:
    left, right = hypotheses.paths[:, 0], hypotheses.paths[:, 1]
    left_anchors = left[:, :, ANCHORS][:, :, None]
    right_anchors = right[:, :, ANCHORS][:, None, :]
    width = right_anchors - left_anchors
    center = (right_anchors + left_anchors) / 2
    if prior is None:
        geometry = (((width - WIDTH_MEAN) / WIDTH_SCALE)**2
                    + ((center - CENTER_MEAN) / CENTER_SCALE)**2).mean(axis=-1)
    else:
        geometry = (((width - prior.width) / np.array([16., 30., 48.]))**2
                    + ((center - prior.center) / np.array([28., 52., 75.]))**2).mean(axis=-1)
    left_support, right_support = hypotheses.support[:, 0, :, None], hypotheses.support[:, 1, None, :]
    evidence = .65 * (left_support + right_support) / 2 + .35 * np.minimum(left_support, right_support)
    score = evidence - config.pair_weight * geometry - config.bend_penalty * (hypotheses.bends[:, None, None] / 12.)**2
    if config.fan_weight and prior is None:
        # Under perspective, lane width should taper toward the same row.
        # Penalize the extrapolated residual width instead of dividing by a
        # possibly tiny width slope. The saturating loss allows other pitches.
        scale = (ROWS[0] - FAN_ROW) / (ROWS[-1] - ROWS[0])
        residual = width[..., 0] - scale * (width[..., -1] - width[..., 0])
        distance = (residual / FAN_RESIDUAL_SCALE)**2
        score -= config.fan_weight * distance / (1 + distance)
    if prior is not None and prior.previous is not None:
        scale = np.array([10., 10., 16.])
        temporal = (np.abs(left_anchors - prior.previous[0, ANCHORS]) / scale
                    + np.abs(right_anchors - prior.previous[1, ANCHORS]) / scale).mean(axis=-1)
        score -= .10 * temporal
    minimum_width = prior.minimum_width if prior is not None else 24.
    score[(width < minimum_width).any(axis=-1) | (width > 530).any(axis=-1)] = -np.inf
    score[np.abs(hypotheses.bends) > config.bend_limit] = -np.inf
    k, i, j = np.unravel_index(np.argmax(score), score.shape)
    coarse = np.stack([left[k, i], right[k, j]])
    bend = int(hypotheses.bends[k])
    refine_width = minimum_width if prior is not None else 20.
    x, value = (_refine(coarse, hypotheses.ridge, hypotheses.t, bend, config.bend_limit, refine_width,
                        hypotheses.near_paint, config.near_weight, subpixel)
                if refine else (coarse, float(bend)))
    return Selection("joint_curve" if abs(value) > 1 else "joint_line", x, coarse, value)


def camera_geometry(observed, baseline):
    """Infer perspective geometry only from two distributed image-supported sides."""
    if not np.isfinite(baseline).all():
        return None
    for lane, curve in zip(observed.points, baseline):
        inliers = np.abs(lane.x - curve[lane.rows]) <= 4
        if inliers.sum() < 5 or np.unique(BLOCKS[lane.rows[inliers]]).size < 3:
            return None
    width = (baseline[1] - baseline[0])[ANCHORS]
    if not (2 <= width[0] <= 210 and 110 <= width[-1] <= 490 and width[-1] - width[0] >= 60):
        return None
    return width, baseline.mean(axis=0)[ANCHORS]


def _narrow_camera_geometry(observed, baseline):
    geometry = camera_geometry(observed, baseline)
    if geometry is not None:
        return geometry
    # A dashed far boundary can momentarily lose support in one row band.
    # Retain the camera hypothesis if the other side still strongly supports it.
    left, right = observed.points
    near_boundary = baseline[0]
    if not np.isfinite(near_boundary).all():
        return None
    strong = np.abs(left.x - near_boundary[left.rows]) <= 4
    if (strong.sum() < 8 or np.unique(BLOCKS[left.rows[strong]]).size < 3
            or near_boundary[0] < 285 or near_boundary[0] - near_boundary[-1] < 60):
        return None
    if np.isfinite(baseline[1]).all():
        inliers = np.abs(right.x - baseline[1, right.rows]) <= 4
        width = (baseline[1] - near_boundary)[ANCHORS]
        if (inliers.sum() >= 3 and np.unique(BLOCKS[right.rows[inliers]]).size >= 2
                and -8 <= width[0] <= 60 and 125 <= width[1] <= 245 and 210 <= width[2] <= 445):
            width[0] = max(width[0], 6.)
            return width, near_boundary[ANCHORS] + width / 2
    # Infer only a broad search prior. The right side still has to be
    # selected by this frame's paint response; there is no history or hold.
    if near_boundary[0] >= 290:
        width = np.array([24., WIDTH_MEAN[1], WIDTH_MEAN[2]])
        return width, near_boundary[ANCHORS] + width / 2
    return None


def prepare(observed, bend_limit, near_weight, *, adaptive=True, wide=True, paint_mix=0.,
            orientation=None, direction_weight=0.):
    geometry = _narrow_camera_geometry(observed, b0(observed)) if adaptive else None
    prior, first_row = None, None
    if geometry is not None:
        width, center = geometry
        vanishing_row = ROWS[0] - (ROWS[-1] - ROWS[0]) * width[0] / (width[-1] - width[0])
        if width[0] <= 60 and vanishing_row >= 190:
            prior = GeometryPrior(width, center, None)
            first_row = int(min(vanishing_row + 16, 235))
    fits = search(observed, bend_limit, wide=wide, first_row=first_row, near_weight=near_weight,
                  paint_mix=.55 if prior is not None else paint_mix, orientation=orientation,
                  direction_weight=direction_weight)
    return fits, prior


def _band_evidence(observed, curve):
    """Check each side at the far end, mid-section and near end separately."""
    limits = (4., 5., 6.)
    signals = (observed.ridge[:6], observed.ridge[6:12], observed.near_paint)
    segments = (curve[:, :6], curve[:, 6:12], curve[:, 12:])
    evidence = np.empty((2, len(signals)))
    supported = np.zeros((2, len(signals)), dtype=bool)
    for band, (segment, signal, falloff) in enumerate(zip(segments, signals, limits)):
        columns = np.rint(segment[:, :, None]).astype(int) + np.arange(-4, 5)
        rows = np.arange(len(signal))[None, :, None]
        distance = np.abs(columns - segment[:, :, None])
        response = signal[rows, np.clip(columns, 0, SIZE[0] - 1)]
        votes = (np.clip(response / 22., 0., 1.) * np.exp(-.5 * (distance / falloff)**2)).max(axis=-1)
        evidence[:, band] = votes.mean(axis=-1)
        supported[:, band] = (votes >= .30).sum(axis=-1) >= (3 if band < 2 else 4)
    return evidence, supported


def choose_supported_curve(observed, seed, candidate, margin):
    """Re-rank the broad parabola using row bands and a same-lane guard."""
    if observed.near_paint is None or abs(candidate.bend - seed.bend) < 2:
        return seed
    offset = np.median(np.abs(candidate.x[:, 4:12] - seed.x[:, 4:12]), axis=1)
    if np.max(offset) > 19.:
        return seed
    initial, _ = _band_evidence(observed, seed.x)
    alternative, supported = _band_evidence(observed, candidate.x)
    gain = alternative - initial
    # Require at least one near marking and both sides in the central region.
    # A single strong response cannot outweigh losses along the other boundary.
    near = supported[:, -1]
    if not near.any() or not supported[:, :2].any(axis=1).all():
        return seed
    weights = np.array([.22, .38, .40])
    score = gain @ weights
    improvement = .75 * score.mean() + .25 * score.min()
    if improvement < margin or score.min() < -.055:
        return seed
    return Selection("supported_curve", candidate.x, candidate.coarse, candidate.bend)


def endpoint_p(observed: Observations, config: PConfig = ENDPOINT_CONFIG) -> Selection:
    """Version with near-paint confirmation and a conservatively penalized parabola."""
    fits, prior = prepare(observed, config.bend_limit, config.near_weight, wide=config.wide_search)
    return select(fits, config, prior=prior, subpixel=True)


def perspective_candidate(observations: Observations, config: PConfig, *, orientation=None,
                          direction_weight=0.) -> Selection:
    fits, prior = prepare(observations, max(config.bend_limit, config.curve_limit), config.near_weight,
                          wide=config.wide_search, paint_mix=config.paint_mix, orientation=orientation,
                          direction_weight=direction_weight)
    return _select_perspective(observations, fits, prior, config)


def _select_perspective(observations, fits, prior, config):
    seed = select(fits, config, prior=prior, subpixel=True)
    if not config.curve_limit:
        return seed
    broad = replace(config, bend_limit=config.curve_limit, bend_penalty=config.curve_penalty)
    return choose_supported_curve(observations, seed, select(fits, broad, prior=prior, subpixel=True),
                                  config.curve_margin)


def compare_pair_evidence(observed, reference, candidate):
    """Return distance and independent side gains for the final pair comparison."""
    initial, _ = _band_evidence(observed, reference)
    alternative, supported = _band_evidence(observed, candidate)
    gain = alternative - initial
    side_gain = gain @ np.array([.25, .40, .35])
    weakest_side = side_gain.min()
    combined = .70 * side_gain.mean() + .30 * weakest_side
    near_gain = np.max(gain[:, -1] * supported[:, -1])
    offset = np.median(np.abs(candidate[:, 4:12] - reference[:, 4:12]), axis=1).max()
    return combined, near_gain, offset, weakest_side, gain[:, -1].min()


def accepts_pair(evidence, *, margin, near_gain, max_offset):
    gain, near, offset, weakest_side, weakest_near = evidence
    return (gain >= margin and near >= near_gain and offset <= max_offset
            and weakest_side >= -.045 and weakest_near >= -.05)


def ridge_pair(observations: Observations, config: PConfig) -> Selection:
    if not config.verify_pair:
        return perspective_candidate(observations, config)
    reference_config = replace(ENDPOINT_CONFIG, bend_limit=min(config.bend_limit, ENDPOINT_CONFIG.bend_limit),
                               near_weight=config.near_weight)
    if observations.near_paint is None:
        return endpoint_p(observations, reference_config)
    limit = max(config.bend_limit, config.curve_limit, reference_config.bend_limit)
    fits, prior = prepare(observations, limit, config.near_weight, wide=config.wide_search,
                          paint_mix=config.paint_mix)
    candidate = _select_perspective(observations, fits, prior, config)
    # An adapted camera uses the same paint mixture in both searches.
    same_bank = (config.near_weight == reference_config.near_weight
                 and config.wide_search == reference_config.wide_search
                 and (prior is not None or config.paint_mix == reference_config.paint_mix))
    reference = (select(fits, reference_config, prior=prior, subpixel=True)
                 if same_bank else endpoint_p(observations, reference_config))
    if np.array_equal(reference.x, candidate.x):
        return reference
    evidence = compare_pair_evidence(observations, reference.x, candidate.x)
    use_candidate = accepts_pair(evidence, margin=config.verification_margin,
                                 near_gain=config.verification_near_gain, max_offset=config.verification_max_offset)
    return replace(candidate, pair_verified=True) if use_candidate else reference


def stripe_bank(observed, centers, mix):
    """Combine explicit paint centers with the ridge signal used by P."""
    far, near = centers[:len(WIDE_ROWS)], centers[len(WIDE_ROWS):]
    wide = (1 - mix) * observed.wide_ridge + mix * far
    ridge = observed.ridge.copy()
    ridge[SEARCH_ROWS] = wide[WIDE_ROWS >= ROWS[0]]
    paint = np.maximum(np.minimum(wide, 1.7 * observed.wide_paint), .85 * far)
    return replace(observed, ridge=ridge, wide_ridge=wide, wide_paint=paint,
                   near_paint=np.maximum(observed.near_paint, .40 * near))


def stripe_agreement(observed, stripe_observed, reference, candidate):
    original_before, _ = _band_evidence(observed, reference)
    original_after, _ = _band_evidence(observed, candidate)
    stripe_before, _ = _band_evidence(stripe_observed, reference)
    stripe_after, _ = _band_evidence(stripe_observed, candidate)
    gain = (.65 * (stripe_after - stripe_before)
            + .35 * (original_after - original_before)) @ np.array([.18, .35, .47])
    offset = np.median(np.abs(reference[:, 4:12] - candidate[:, 4:12]), axis=1).max()
    return .75 * gain.mean() + .25 * gain.min(), gain.min(), offset


def accepts_stripe(evidence, margin):
    combined, weakest, offset = evidence
    return combined > margin and weakest > -.045 and (offset < 22 or weakest > .07)


def proposed(observations: Observations, config: PConfig = PConfig()) -> Selection:
    reference = ridge_pair(observations, config)
    if (not (config.stripe_mix or config.direction_weight or config.far_join)
            or observations.image is None or observations.wide_ridge is None
            or observations.wide_paint is None or observations.near_paint is None):
        return reference
    centers = stripe_centers(observations.image)
    paint_config = replace(config, near_weight=config.stripe_near_weight)
    alternate = stripe_bank(observations, centers, config.stripe_mix or 1.)
    if config.stripe_mix:
        candidate = perspective_candidate(alternate, paint_config)
        evidence = stripe_agreement(observations, alternate, reference.x, candidate.x)
        if accepts_stripe(evidence, config.stripe_margin):
            reference = replace(candidate, stripe_verified=True)
    if config.direction_weight and np.isfinite(reference.x).all():
        field = tangent_field(observations.image)
        candidate = perspective_candidate(alternate, paint_config, orientation=field,
                                          direction_weight=config.direction_weight)
        evidence = path_evidence(observations, centers)
        gains = directional_gain(reference.x, candidate.x, evidence, field[:, WIDE_ROWS.searchsorted(ROWS[0]):])
        result = select_paths(reference.x, candidate.x, gains, config.direction_margin)
        if result is not reference.x:
            reference = replace(reference, x=result, direction_verified=True)
    result = refine_far(reference.x, observations.image, config.far_join, config.far_margin)
    if result is not reference.x:
        return replace(reference, x=result, far_corrected=True)
    return reference


def previous_p(observed) -> Selection:
    config = replace(ENDPOINT_CONFIG, pair_weight=.05, near_weight=0.)
    return select(search(observed, config.bend_limit), config)
