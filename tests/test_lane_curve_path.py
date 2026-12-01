import numpy as np

from lane_curvature.curve_path import path_gain, refine_paths, select_paths
from lane_curvature.features import ROWS


def test_refines_independent_curves_across_missing_paint():
    t = np.linspace(-1, 1, len(ROWS))
    seed = np.stack((250 - 40 * t, 400 + 50 * t))
    truth = seed + np.stack((12 * t**2 + 5 * t, -7 * t**2 + 4 * t))
    paint = np.zeros((len(ROWS), 640))
    columns = truth.round().astype(int)
    for delta in (-1, 0, 1):
        paint[np.arange(len(ROWS)), columns + delta] = 1 - .15 * abs(delta)
    paint[8:13] = 0
    candidate = refine_paths(seed, paint, 24)
    selected = select_paths(seed, candidate, path_gain(paint, seed, candidate), .015)
    assert np.abs(selected - truth).mean() < 2.5
    assert np.abs(selected[:, [0, -1]] - truth[:, [0, -1]]).max() < 6.


def test_does_not_invent_an_offset_when_paint_is_missing():
    seed = np.stack((np.full(len(ROWS), 250.), np.full(len(ROWS), 400.)))
    no_paint = np.zeros((len(ROWS), 640))
    candidate = refine_paths(seed, no_paint, 12)
    assert select_paths(seed, candidate, path_gain(no_paint, seed, candidate), .015) is seed


def test_does_not_adopt_crossing_lane_boundaries():
    seed = np.stack((np.full(len(ROWS), 250.), np.full(len(ROWS), 275.)))
    candidate = seed + np.array([[20], [-20]])
    assert select_paths(seed, candidate, np.array([.2, .2]), .015) is seed
