"""Shared inputs, scoring and plots for the four lane experiments."""

import json
from pathlib import Path
import sys

import cv2
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from lane_curvature.features import ROWS, SIZE, observe as observe_image
from lane_curvature.metrics import lane_metrics
from lane_curvature.baselines import b0, b1
from lane_curvature.proposed import PConfig, proposed


COLORS = {"B0": "#ff9f40", "B1": "#d487ff", "P": "#71e082", "truth": "#3ee5ff"}


def observe_sample(sample, image=None):
    if image is None:
        image = sample.read_image()
    return observe_image(image, full_roi=sample.row_transform is not None)


def read_config(path):
    if path is None:
        return PConfig()
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload["split"] != "dev":
        raise ValueError("Method parameters must come from DEV")
    if "fan_weight" not in payload["parameters"]:
        raise ValueError("This parameter file predates the perspective and curve evidence search. Run E2 again.")
    return PConfig(**{"verify_pair": False, "stripe_mix": 0., "direction_weight": 0., "far_join": 0,
                      **payload["parameters"]})


def compare(observations, config):
    chosen = proposed(observations, config)
    return {"B0": b0(observations), "B1": b1(observations), "P": chosen.x}, chosen


def score(sample, method, prediction, *, truth=None, **details):
    if truth is None:
        truth = sample.truth
    return dict(source=sample.source, clip=sample.clip, split=sample.split, tier=sample.tier,
                sagitta_px=sample.sagitta, visibility=sample.visibility, method=method,
                **lane_metrics(truth, prediction), **details)


def summarize(rows, group_by):
    return rows.groupby(group_by, sort=False, observed=True).agg(
        images=("source", "size"), clips=("clip", "nunique"), acc5=("acc5", "mean"),
        left_acc5=("left_acc5", "mean"), right_acc5=("right_acc5", "mean"),
        mae_cap50=("mae_cap50", "mean"), missing=("missing", "mean"),
        endpoint_cap50=("endpoint_cap50", "mean"),
        far_endpoint_cap50=("far_endpoint_cap50", "mean"),
        near_endpoint_cap50=("near_endpoint_cap50", "mean"),
    ).reset_index()


def draw_lanes(axis, curves, color, *, linestyle="-", width=1.4):
    for lane in curves:
        axis.plot(lane, ROWS, color=color, linestyle=linestyle, linewidth=width)


def draw_frame(axis, image, title=""):
    axis.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    axis.set(xlim=(0, SIZE[0] - 1), ylim=(330, 187), title=title)
    axis.axis("off")


def draw_comparison(axis, image, truth, prediction, method, title):
    draw_frame(axis, image, title)
    draw_lanes(axis, truth, COLORS["truth"], linestyle="--")
    draw_lanes(axis, prediction, COLORS[method])


def save_plot(figure, filename):
    figure.savefig(filename, dpi=135, bbox_inches="tight")
    plt.close(figure)
