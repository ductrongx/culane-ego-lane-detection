"""Regression checks for marking-center extraction."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lane_curvature.stripe_evidence import stripe_centers  # noqa: E402


def test_stripe_center_peaks_in_the_middle_and_ignores_broad_band():
    image = np.full((360, 640, 3), 65, dtype=np.uint8)
    image[:, 97:104] = 220
    image[:, 367:415] = 220
    votes = stripe_centers(image)
    assert np.all(votes.argmax(axis=1) == 100)
    assert np.all(votes[:, 367:415] == 0)
