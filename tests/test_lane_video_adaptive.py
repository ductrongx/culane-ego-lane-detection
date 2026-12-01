import numpy as np

from lane_curvature.features import ROWS, SIZE
from lane_curvature.video_follow import _fit_boundary, _tracks_yellow, _yellow_center


def test_yellow_center_prefers_middle_of_a_narrow_saturated_band():
    color = np.zeros((2, SIZE[0]))
    color[0, 190:201] = 1
    color[1, 190:230] = 1
    center = _yellow_center(color)
    assert center[0].argmax() == 195
    assert center[0, 195] > center[0, 199]
    assert not center[1].any()


def test_recovery_color_must_follow_the_current_marking():
    lane = np.full(len(ROWS), 240.)
    yellow = np.zeros((len(ROWS), SIZE[0]))
    evidence = np.zeros_like(yellow)
    yellow[:, 260] = 1.
    evidence[:, 240] = 1.
    assert not _tracks_yellow(lane, yellow, evidence)
    yellow[:5, 241] = 1.
    evidence[:5, 241] = 1.
    assert _tracks_yellow(lane, yellow, evidence)


def test_adaptive_prior_relaxes_for_a_visible_turn_at_the_far_end():
    reference = 350. + (ROWS - 215)
    truth = reference + np.maximum(240 - ROWS, 0.) ** 2 / 65.
    evidence = np.zeros((len(ROWS), SIZE[0]))
    evidence[np.arange(len(ROWS)), np.rint(truth).astype(int)] = 1.
    previous, _ = _fit_boundary(evidence, reference, 29)
    current, _ = _fit_boundary(evidence, reference, 29, adaptive=True)
    far = ROWS <= 240
    assert np.abs(current[far] - truth[far]).mean() < np.abs(previous[far] - truth[far]).mean()
