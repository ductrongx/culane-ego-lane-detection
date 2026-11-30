"""Select a lane model using image evidence on held-out bands of rows."""

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .baselines import QUADRATIC, fit_separate, robust_fit
from .features import BLOCKS, SEARCH_ROWS, SIZE, T, Observations


@dataclass(frozen=True)
class PConfig:
    coupling: float = 2.0
    min_gain: float = .018

    def __post_init__(self):
        if not np.isfinite([self.coupling, self.min_gain]).all() or min(self.coupling, self.min_gain) < 0:
            raise ValueError("Coupling and minimum evidence gain must be finite and nonnegative")


@dataclass(frozen=True)
class Fit:
    x: np.ndarray
    evidence: np.ndarray


@dataclass(frozen=True)
class Selection:
    model: str
    x: np.ndarray
    gain: np.ndarray


ZERO = np.zeros_like(QUADRATIC)
PAIR_BASIS = np.array([np.hstack((QUADRATIC, ZERO)), np.hstack((ZERO, QUADRATIC))])


def _fit_pair(points, coupling, huber_px, omit=None):
    matrices, values, weights = [], [], []
    for basis, lane in zip(PAIR_BASIS, points):
        keep = BLOCKS[lane.rows] != omit if omit is not None else slice(None)
        rows = lane.rows[keep]
        if np.unique(BLOCKS[rows]).size < 3:
            return np.full((2, len(T)), np.nan)
        matrices.append(basis[rows])
        values.append(lane.x[keep])
        weights.append(lane.weights[keep])
    penalty = np.sqrt(coupling) * np.array([0, 0, 1, 0, 0, -1])
    coefficients = robust_fit(np.vstack(matrices), np.concatenate(values), np.concatenate(weights), huber_px, penalty)
    return PAIR_BASIS @ coefficients


def _evidence(ridge, x):
    """Interpolate full-width image response at the curve and 10 px to either side."""
    columns = np.arange(SIZE[0])
    samples = [np.array([np.interp(x + offset, columns, row, left=0, right=0) for row, x in zip(ridge, side)])
               for side in x for offset in (0, -10, 10)]
    center, left, right = np.array(samples).reshape(2, 3, -1).transpose(1, 0, 2)
    return np.clip((center - .5 * (left + right)) / 22, -.4, 1)


def candidates(observations: Observations, *, couplings=(2.0,), huber_px=3.0):
    """Fit line, independent quadratic and the requested coupled quadratics once."""
    points = observations.points
    fitters = {
        "line": lambda omit: fit_separate(points, 1, huber_px, omit),
        "independent": lambda omit: fit_separate(points, 2, huber_px, omit),
    }
    for coupling in couplings:
        if coupling > 0:
            fitters[coupling] = lambda omit, strength=coupling: _fit_pair(points, strength, huber_px, omit)
    ridge = gaussian_filter1d(observations.ridge, 2.0, axis=1)
    can_validate = all(np.unique(BLOCKS[lane.rows]).size >= 4 for lane in points)
    fits = {}
    for name, fit in fitters.items():
        full = fit(None)
        evidence = np.full((2, len(T)), np.nan)
        if can_validate:
            for block in np.unique(BLOCKS[SEARCH_ROWS]):
                held = (BLOCKS == block) & SEARCH_ROWS
                predicted = fit(block)[:, held]
                if np.isfinite(predicted).all():
                    evidence[:, held] = _evidence(ridge[held], predicted)
        fits[name] = Fit(full, evidence)
    return fits


def _valid_pair(x):
    return np.isfinite(x).all() and np.all(x[1] - x[0] >= 20) and np.all((x >= 0) & (x < SIZE[0]))


def select(fits, config: PConfig, *, gate=True, curves=True) -> Selection:
    base = fits["line"]
    result = Selection("line", base.x, np.zeros(2))
    if not curves:
        return result
    names = [("independent", "independent")]
    if config.coupling > 0:
        names.insert(0, ("paired", config.coupling))
    best_gain = config.min_gain
    for name, key in names:
        candidate = fits[key]
        if not _valid_pair(candidate.x):
            continue
        gain = (candidate.evidence[:, SEARCH_ROWS] - base.evidence[:, SEARCH_ROWS]).mean(axis=1)
        if not gate:
            return Selection(name, candidate.x, gain)
        if gain.mean() > best_gain and np.min(gain) >= -.03:
            result = Selection(name, candidate.x, gain)
            best_gain = gain.mean()
    return result


def proposed(observations: Observations, config: PConfig = PConfig()) -> Selection:
    return select(candidates(observations, couplings=(config.coupling,)), config)
