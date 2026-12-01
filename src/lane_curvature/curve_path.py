"""Follow paint through dashed gaps and refine each lane's curvature locally."""

import numpy as np
from scipy.ndimage import maximum_filter1d

from .features import ROWS, SEARCH_ROWS, WIDE_ROWS


def path_evidence(observed, centers):
    stripe = centers[WIDE_ROWS.searchsorted(ROWS[0]):]
    raw = np.vstack((observed.ridge[SEARCH_ROWS], observed.near_paint))
    return (.65 * np.clip(stripe / 16., 0, 1) + .35 * np.clip(raw / 22., 0, 1))


def follow_paths(seed, evidence, radius):
    """Track lateral offset and its change, starting from the selected ego-lane pair."""
    speed = np.arange(-5, 6)
    offset = np.arange(-radius, radius + 1)
    shift = np.clip(np.arange(len(offset))[:, None] - speed, 0, len(offset) - 1)
    valid = (offset[:, None] - speed >= -radius) & (offset[:, None] - speed <= radius)
    acceleration = .035 * np.abs(speed[:, None] - speed)
    columns = np.rint(seed).astype(int)[:, :, None] + offset
    votes = maximum_filter1d(evidence, 3, axis=1)[np.arange(len(ROWS))[None, :, None],
                                                  np.clip(columns, 0, evidence.shape[1] - 1)]
    distance = .095 * np.square(offset / 13.)
    votes = np.where((columns >= 0) & (columns < evidence.shape[1]), votes, -np.inf)
    state = votes[:, 0, :, None] - distance[:, None] - .025 * np.abs(speed)
    history = []
    for row in range(1, len(ROWS)):
        choices = state[:, shift, :] - acceleration
        history.append(choices.argmax(axis=-1))
        state = (choices.max(axis=-1) + votes[:, row, :, None] - distance[:, None]
                 - .012 * np.abs(speed))
        state[:, ~valid] = -np.inf
    positions, speeds = np.unravel_index(state.reshape(len(seed), -1).argmax(axis=1), state.shape[1:])
    sides = np.arange(len(seed))
    traced = np.empty(seed.shape, dtype=int)
    for row in range(len(ROWS) - 1, 0, -1):
        traced[:, row] = positions
        speeds, positions = history[row - 1][sides, positions, speeds], shift[positions, speeds]
    traced[:, 0] = positions
    weights = votes[sides[:, None], np.arange(len(ROWS)), traced]
    return offset[traced], weights


def refine_paths(seed, evidence, radius):
    offsets, votes = follow_paths(seed, evidence, radius)
    t = np.linspace(-1., 1., len(ROWS))
    basis = np.column_stack((np.ones(len(t)), t, t ** 2, t ** 3))
    result = seed.copy()
    for side, (offset, vote) in enumerate(zip(offsets, votes)):
        supported = vote > .20
        if supported.sum() < 6 or np.ptp(ROWS[supported]) < 30:
            continue
        design = basis[supported]
        weight = vote[supported]
        normal = design.T @ (design * weight[:, None]) + np.diag([.25, .35, .55, .8])
        result[side] += basis @ np.linalg.solve(normal, design.T @ (offset[supported] * weight))
    return result


def path_gain(evidence, reference, candidate):
    """Measure paint agreement per side with extra weight at the two endpoints."""
    def sample(paths):
        columns = np.rint(paths).astype(int)[:, :, None] + np.arange(-3, 4)
        gathered = evidence[np.arange(len(ROWS))[None, :, None], np.clip(columns, 0, evidence.shape[1] - 1)]
        distance = np.abs(paths[:, :, None] - columns)
        return (gathered * np.exp(-distance ** 2 / 8)).max(axis=-1)

    weight = np.where((ROWS <= 235) | (ROWS >= 290), 1.4, 1.)
    return np.average(sample(candidate) - sample(reference), axis=1, weights=weight)


def select_paths(seed, candidate, gains, margin):
    use = gains > margin
    selected = np.where(use[:, None], candidate, seed)
    width = selected[1] - selected[0]
    if (width < np.minimum(8., seed[1] - seed[0])).any() or (width > 530.).any():
        return seed
    return selected if use.any() else seed
