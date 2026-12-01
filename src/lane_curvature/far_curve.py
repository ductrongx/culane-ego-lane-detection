"""Fit an independent, smoothly joined correction at the far end of each lane."""

from functools import lru_cache

import numpy as np
from scipy.ndimage import maximum_filter1d

from .directional_evidence import aligned_support, tangent_field
from .features import ROWS, SIZE, _ridge_response
from .stripe_evidence import stripe_centers


FAR_ROWS = np.arange(198, 262, 3)


def far_evidence(image):
    centers = stripe_centers(image, FAR_ROWS)
    ridges = _ridge_response(image, FAR_ROWS, .7)
    votes = .60 * np.clip(centers / 15., 0., 1.) + .40 * np.clip(ridges / 16., 0., 1.)
    return maximum_filter1d(votes, 3, axis=1), tangent_field(image, FAR_ROWS)


@lru_cache(maxsize=6)
def _corrections(join):
    axis = np.arange(-24., 25., 2.)
    amplitudes = np.tile(axis, 2)
    powers = np.repeat((2, 3), len(axis))
    # The value and slope of the correction are both zero at the join.
    def shape(rows):
        distance = np.maximum(0., (join - rows) / (join - ROWS[0]))
        return amplitudes[:, None] * distance ** powers[:, None]

    return amplitudes, shape(FAR_ROWS), shape(ROWS)


def far_candidates(seed, evidence, join):
    amplitudes, probes, corrections = _corrections(join)
    coordinates = (ROWS[:9] - ROWS[0]) / 40.
    probe_coordinates = (FAR_ROWS - ROWS[0]) / 40.
    seed_curves = np.polynomial.polynomial.polyfit(coordinates, seed[:, :9].T, 2)
    extended = np.polynomial.polynomial.polyval(probe_coordinates, seed_curves)
    candidates = extended[:, None, :] + probes
    columns = np.rint(candidates).astype(int)
    slopes = np.gradient(candidates, FAR_ROWS, axis=-1)
    votes, field = evidence
    support = aligned_support(votes, field, np.clip(columns, 0, SIZE[0] - 1), slopes, .55)
    support[(columns < 0) | (columns >= SIZE[0])] = 0.
    distinct = extended[1] - extended[0] >= 18.
    # The higher rows provide corroboration where both lanes are still separable.
    far = distinct & (FAR_ROWS >= 210) & (FAR_ROWS <= 225)
    middle = distinct & (FAR_ROWS > 225) & (FAR_ROWS <= max(240, join - 3))
    if far.sum() < 3 or middle.sum() < 3:
        return seed, np.full(2, -np.inf)
    original = np.flatnonzero(amplitudes == 0)[0]
    # The near part of the proposed correction must attach to a real pair of
    # markings. A strong isolated edge at the horizon cannot establish that.
    anchor = (FAR_ROWS >= 231) & (FAR_ROWS <= 255)
    connected = (support[:, original, anchor] > .36).sum(axis=-1) >= 6
    if not connected.all():
        return seed, np.full(2, -np.inf)
    far_gain = (support[..., far] - support[:, original:original + 1, far]).mean(axis=-1)
    middle_gain = (support[..., middle] - support[:, original:original + 1, middle]).mean(axis=-1)
    quality = .78 * far_gain + .22 * middle_gain - .035 * (amplitudes / 12.) ** 2
    enough = (support[..., far] > .25).sum(axis=-1) >= max(2, (far.sum() + 1) // 2)
    quality = np.where(enough & (middle_gain >= -.12), quality, -np.inf)
    best = quality.argmax(axis=1)
    gain = quality[np.arange(2), best]
    return seed + np.where(np.isfinite(gain[:, None]), corrections[best], 0.), gain


def choose_far(seed, candidates, gains, margin):
    active = (gains > margin) & np.any(np.abs(candidates - seed) >= 1., axis=1)
    if not active.any():
        return seed
    lanes = np.where(active[:, None], candidates, seed)
    if (lanes[1] - lanes[0] < np.minimum(12., seed[1] - seed[0])).any():
        return seed
    return lanes if (lanes >= 0).all() and (lanes < SIZE[0]).all() else seed


def refine_far(seed, image, join, margin):
    if not join or not np.isfinite(seed).all():
        return seed
    candidates, gains = far_candidates(seed, far_evidence(image), join)
    return choose_far(seed, candidates, gains, margin)
