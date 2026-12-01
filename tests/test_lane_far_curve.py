import numpy as np

from lane_curvature.far_curve import FAR_ROWS, choose_far, far_candidates
from lane_curvature.features import ROWS, SIZE


def test_far_end_bends_independently_and_leaves_the_lower_segment_untouched():
    seed = np.stack((310 - (ROWS - 215), 410 + (ROWS - 215)))
    right_offset = lambda rows: 14 * np.maximum(0., (240 - rows) / 25.) ** 3
    lanes = np.stack((310 - (FAR_ROWS - 215), 410 + (FAR_ROWS - 215) + right_offset(FAR_ROWS)))
    vote = np.zeros((len(FAR_ROWS), SIZE[0]))
    for delta in (-1, 0, 1):
        vote[np.arange(len(FAR_ROWS)), np.rint(lanes).astype(int) + delta] = 1. - .25 * abs(delta)
    field = np.zeros((2, *vote.shape))

    candidate, gain = far_candidates(seed, (vote, field), 240)
    result = choose_far(seed, candidate, gain, .05)
    np.testing.assert_array_equal(result[0], seed[0])
    np.testing.assert_array_equal(result[:, ROWS >= 240], seed[:, ROWS >= 240])
    np.testing.assert_allclose(result[1], seed[1] + right_offset(ROWS), atol=2.)


def test_far_end_cannot_cross_the_other_lane():
    seed = np.stack((300 - (ROWS - 215), 315 + (ROWS - 215)))
    alternatives = seed.copy()
    alternatives[0, 0] += 30
    assert choose_far(seed, alternatives, np.array([1., 0.]), .05) is seed


def test_an_isolated_far_edge_does_not_supply_a_lane_pair():
    seed = np.stack((310 - (ROWS - 215), 410 + (ROWS - 215)))
    vote = np.zeros((len(FAR_ROWS), SIZE[0]))
    far = FAR_ROWS <= 225
    vote[far, (410 + FAR_ROWS[far] - 215) + 10] = 1.
    field = np.zeros((2, *vote.shape))
    candidate, gain = far_candidates(seed, (vote, field), 240)
    assert choose_far(seed, candidate, gain, .20) is seed
