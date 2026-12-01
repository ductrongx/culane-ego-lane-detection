"""Regression checks for the near-end and perspective evidence gates."""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lane_curvature.features import LanePoints, Observations, ROWS, SIZE  # noqa: E402
from lane_curvature.proposed import (  # noqa: E402
    PConfig, Selection, _narrow_camera_geometry, accepts_pair, camera_geometry, choose_supported_curve,
    compare_pair_evidence, proposed,
)


def test_narrow_perspective_retains_geometry_when_one_dashed_band_disappears():
    baseline = np.array([np.linspace(297, 191, len(ROWS)), np.linspace(314, 514, len(ROWS))])
    left_rows, right_rows = np.arange(12), np.array([3, 4, 6, 7])
    left = LanePoints(left_rows, baseline[0, left_rows], np.ones(left_rows.size))
    right = LanePoints(right_rows, baseline[1, right_rows], np.ones(right_rows.size))
    observed = Observations(np.zeros((len(ROWS), SIZE[0])), baseline, (left, right))

    assert camera_geometry(observed, baseline) is None
    width, center = _narrow_camera_geometry(observed, baseline)
    assert np.allclose(width[[0, -1]], [17, 323])
    assert np.allclose(center[[0, -1]], baseline[:, [0, -1]].mean(axis=0))


def test_no_near_paint_leaves_the_curves_unchanged():
    left_x = np.rint(np.linspace(280, 200, len(ROWS))).astype(int)
    right_x = np.rint(np.linspace(375, 485, len(ROWS))).astype(int)
    baseline = np.array([left_x, right_x])
    active = np.arange(12)
    ridge = np.zeros((len(ROWS), SIZE[0]), dtype=np.float32)
    ridge[active, left_x[active]] = ridge[active, right_x[active]] = 18
    points = tuple(LanePoints(active, lane[active], np.ones(active.size)) for lane in baseline)
    observed = Observations(ridge, baseline, points, near_paint=np.zeros((10, SIZE[0])))
    config = PConfig(bend_limit=16, near_weight=.12, wide_search=False)

    with_empty_tail = proposed(observed, config)
    without_tail = proposed(observed, replace(config, near_weight=0.))
    assert np.array_equal(with_empty_tail.x, without_tail.x)


def test_broad_curve_requires_evidence_and_preserves_the_lane_identity():
    linear = np.array([np.linspace(280, 185, 22), np.linspace(369, 495, 22)])
    t = np.linspace(-1, 1, len(ROWS))
    curved = linear + 12 * (t**2 - 1)
    seed = Selection("joint_line", linear, linear, 0.)
    candidate = Selection("joint_curve", curved, curved, 12.)
    ridge = np.zeros((len(ROWS), SIZE[0]), dtype=np.float32)
    ridge[np.arange(len(ROWS)), np.rint(curved).astype(int)] = 22
    no_points = LanePoints(np.array([], dtype=int), np.array([]), np.array([]))
    observed = Observations(ridge, linear, (no_points, no_points), near_paint=ridge[12:])

    assert choose_supported_curve(observed, seed, candidate, .015).model == "supported_curve"
    assert choose_supported_curve(replace(observed, near_paint=None), seed, candidate, .015) is seed
    shifted = replace(candidate, x=curved + 45)
    assert choose_supported_curve(observed, seed, shifted, .015) is seed
    verify = dict(margin=0., near_gain=0., max_offset=12.)
    assert accepts_pair(compare_pair_evidence(observed, linear, curved), **verify)
    assert not accepts_pair(compare_pair_evidence(observed, linear, shifted.x), **verify)
