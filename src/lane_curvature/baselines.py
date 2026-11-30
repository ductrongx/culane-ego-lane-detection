"""B0 and B1 differ only in the degree of their robust lane fits."""

import numpy as np

from .features import BLOCKS, T, LanePoints, Observations


LINE = np.polynomial.polynomial.polyvander(T, 1)
QUADRATIC = np.polynomial.polynomial.polyvander(T, 2)


def robust_fit(matrix, targets, weights, huber_px, penalty=None):
    """Fit with seven IRLS iterations and an optional quadratic penalty row."""
    current = weights
    for _ in range(7):
        scale = np.sqrt(current)
        design = matrix * scale[:, None]
        rhs = targets * scale
        if penalty is not None:
            design = np.vstack((design, penalty))
            rhs = np.append(rhs, 0.)
        coefficients = np.linalg.lstsq(design, rhs, rcond=None)[0]
        residual = np.maximum(np.abs(matrix @ coefficients - targets), 1e-6)
        current = weights * np.minimum(1., huber_px / residual)
    return coefficients


def fit_separate(points, degree, huber_px=3.0, omit=None):
    basis = LINE if degree == 1 else QUADRATIC
    curves = np.full((2, len(T)), np.nan)
    for side, lane in enumerate(points):
        keep = BLOCKS[lane.rows] != omit if omit is not None else slice(None)
        rows = lane.rows[keep]
        if np.unique(BLOCKS[rows]).size >= degree + 1:
            coefficients = robust_fit(basis[rows], lane.x[keep], lane.weights[keep], huber_px)
            curves[side] = basis @ coefficients
    return curves


def b0(observations: Observations, *, huber_px: float = 3.0) -> np.ndarray:
    return fit_separate(observations.points, 1, huber_px)


def b1(observations: Observations, *, huber_px: float = 3.0) -> np.ndarray:
    return fit_separate(observations.points, 2, huber_px)


def fit_reference(truth: np.ndarray, degree: int) -> np.ndarray:
    """Oracle diagnostic using annotation points with uniform initial weights."""
    points = tuple(LanePoints(np.arange(len(T)), side, np.ones(len(T))) for side in truth)
    return fit_separate(points, degree)
