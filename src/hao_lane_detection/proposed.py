"""Entries for the locked Hạo v0.2 detector and tangent fit."""

import json
from importlib.resources import files

from lane_curvature.proposed import PConfig, proposed

from .pipeline import HaoLaneDetectorV01, LanePriors, tangent_extension


def create_v02():
    lock = json.loads(files(__package__).joinpath("locked_params.json").read_text(encoding="utf-8"))
    priors = LanePriors(**{
        key: tuple(value) if isinstance(value, list) else value for key, value in lock["priors"].items()
    })
    return HaoLaneDetectorV01(priors, **lock["params"], curve_link=False, term_weights=(1., 1., 0.))


def predict(observations, config=PConfig()):
    return tangent_extension(proposed(observations, config).x)
