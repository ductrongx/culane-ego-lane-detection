import cv2
import numpy as np

from lane_curvature.directional_evidence import aligned_support, tangent_field
from lane_curvature.features import ROWS, SIZE, WIDE_ROWS
from lane_curvature.video_follow import _yellow_recovery


def test_local_tangent_ranks_the_marking_direction_above_its_mirror():
    image = np.zeros((SIZE[1], SIZE[0], 3), dtype=np.uint8)
    cv2.line(image, (100, 180), (260, 340), (230, 230, 230), 6)
    columns = WIDE_ROWS - 80
    field = tangent_field(image)[:, :len(WIDE_ROWS)]
    votes = np.ones(field.shape[1:])
    good = aligned_support(votes, field, columns, np.ones(len(columns)), .4)
    mirrored = aligned_support(votes, field, columns, -np.ones(len(columns)), .4)
    assert good.mean() > mirrored.mean() + .35


def test_yellow_recovery_requires_a_distributed_marking_away_from_current_track():
    image = np.zeros((SIZE[1], SIZE[0], 3), dtype=np.uint8)
    cv2.line(image, (425, 215), (238, 325), (25, 210, 230), 7)
    expected = 425 - (ROWS - 215) * 187 / 110
    lost = _yellow_recovery(image, expected - 80)
    assert lost is not None
    np.testing.assert_allclose(lost, expected, atol=4.)
    assert _yellow_recovery(image, expected) is None
    assert _yellow_recovery(np.zeros_like(image), expected - 80) is None
