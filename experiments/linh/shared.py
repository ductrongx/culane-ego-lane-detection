"""Shared inputs, scoring and plotting for the Linh E1-E4 experiments."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
from matplotlib import pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ha.baseline import hough_baseline
from ha.proposed import HyperbolaConfig, hyperbola_ransac
from lane_curvature.baselines import b0, b1
from lane_curvature.data import SCREENED, TIERS, load_samples
from lane_curvature.features import ROWS, SIZE, resize_image
from lane_curvature.metrics import lane_metrics
from lane_curvature.proposed import PConfig, proposed
from linh_.method import (DEFAULT_CONFIG, HYPERBOLA_CONFIG as LINH_HA_CONFIG,
                          P_CONFIG as LINH_P_CONFIG, SelectorConfig, select)

PALETTE = {
    "B0": "#ff9f40",
    "B1": "#d487ff",
    "P": "#71e082",
    "HA_hough": "#c9c9c9",
    "HA_hyperbola": "#e05fd0",
    "Linh": "#3ee5ff",
    "truth": "#ffffff",
}
TIER_LABELS = {"near_straight": "Near straight", "mild_curve": "Mild curve", "clear_curve": "Clear curve"}
TIER_EDGES = (0.0, 1.5, 3.5, np.inf)
DEFAULT_P_CONFIG = PConfig()
DEFAULT_HA_CONFIG = HyperbolaConfig()


def arguments(experiment: str, split: str, *, limit_default: int | None = None) -> tuple[argparse.Namespace, list]:
    parser = argparse.ArgumentParser(description=f"CULane lane-curvature experiment {experiment.upper()}")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data_2" / "manifest.csv")
    parser.add_argument("--output-dir", type=Path,
                        default=ROOT / "experiments" / "linh" / "outputs" / experiment)
    parser.add_argument("--limit", type=int, default=limit_default,
                        help="Stratified dry run; every tier is represented")
    parser.add_argument("--params", type=Path, help="Locked selected_params.json from DEV E2")
    args = parser.parse_args()
    if args.limit is not None and args.limit < len(TIERS):
        parser.error("--limit must be at least three to include all tiers")
    cv2.setNumThreads(1)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    samples = load_samples(args.manifest, split, limit=args.limit)
    return args, samples


def read_locked(path: Path | None) -> tuple[SelectorConfig, PConfig, HyperbolaConfig]:
    if path is None:
        return DEFAULT_CONFIG, LINH_P_CONFIG, LINH_HA_CONFIG
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("split") != "dev":
        raise ValueError("Method parameters must be selected on DEV")
    return (SelectorConfig(**payload["selector"]), PConfig(**payload["p"]),
            HyperbolaConfig(**payload["hyperbola"]))


def read_selector_config(path: Path | None) -> SelectorConfig:
    return read_locked(path)[0]


def image_brightness(image: np.ndarray) -> float:
    return float(cv2.cvtColor(resize_image(image), cv2.COLOR_BGR2GRAY).mean())


def predictions(observations, image, *, selector: SelectorConfig = DEFAULT_CONFIG,
                p_config: PConfig = DEFAULT_P_CONFIG, ha_config: HyperbolaConfig = DEFAULT_HA_CONFIG,
                full: bool = True) -> dict[str, np.ndarray]:
    """B0/B1/P/HA/Linh predictions; the expensive Hough fallback is optional."""
    p = proposed(observations, p_config).x
    ha = hyperbola_ransac(image, cfg=ha_config)
    b1_curve = b1(observations)
    chosen, _, _, _ = select(observations, image, p=p, ha=ha, b1_curve=b1_curve, config=selector)
    curves = {"B0": b0(observations), "B1": b1_curve, "P": p, "HA_hyperbola": ha, "Linh": chosen}
    if full:
        curves["HA_hough"] = hough_baseline(image)
    return curves


def score(sample, method: str, prediction: np.ndarray, *, truth=None, brightness=None, **details) -> dict:
    if truth is None:
        truth = sample.truth
    row = {
        "source": sample.source,
        "clip": sample.clip,
        "split": sample.split,
        "tier": sample.tier,
        "sagitta_px": sample.sagitta,
        "visibility": sample.visibility,
        "min_paint": sample.min_paint,
        "source_category": sample.source_category,
        "method": method,
        **lane_metrics(truth, prediction),
        **details,
    }
    if brightness is not None:
        row["brightness"] = brightness
    return row


def summarize(rows: pd.DataFrame, group_by: list[str]) -> pd.DataFrame:
    return rows.groupby(group_by, sort=False, observed=True).agg(
        images=("source", "size"),
        clips=("clip", "nunique"),
        acc5=("acc5", "mean"),
        left_acc5=("left_acc5", "mean"),
        right_acc5=("right_acc5", "mean"),
        mae_cap50=("mae_cap50", "mean"),
        missing=("missing", "mean"),
        endpoint_cap50=("endpoint_cap50", "mean"),
        far_endpoint_cap50=("far_endpoint_cap50", "mean"),
        near_endpoint_cap50=("near_endpoint_cap50", "mean"),
    ).reset_index()


def save_rows(rows: list[dict], output_dir: Path, name: str = "per_image.csv") -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame.to_csv(output_dir / name, index=False)
    return frame


def save_summary(frame: pd.DataFrame, groups: list[str], output_dir: Path, name: str = "summary.csv") -> pd.DataFrame:
    summary = summarize(frame, groups)
    summary.to_csv(output_dir / name, index=False)
    print(summary.round(4).to_string(index=False), flush=True)
    return summary


def balanced_acc(frame: pd.DataFrame, method: str) -> float:
    values = [frame[(frame.method == method) & (frame.tier == tier)].acc5.mean() for tier in TIERS]
    return float(np.mean(values))


def save_json(payload: dict, path: Path) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def draw_frame(axis, image, title: str = "") -> None:
    axis.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    axis.set(xlim=(0, SIZE[0] - 1), ylim=(330, 187), title=title)
    axis.axis("off")


def draw_lanes(axis, curves, color, *, linestyle: str = "-", width: float = 1.6, label: str | None = None) -> None:
    for index, lane in enumerate(curves):
        axis.plot(lane, ROWS, color=color, linestyle=linestyle, linewidth=width,
                  label=label if index == 0 else None)


def save_plot(figure, filename: Path) -> None:
    figure.savefig(filename, dpi=140, bbox_inches="tight")
    plt.close(figure)


def sagitta_bins(values: pd.Series, edges) -> pd.Series:
    return pd.cut(values, edges, right=False)


def aggregate_scope(frame: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Summarize all images, with a screened-only row set tagged by scope."""
    parts = []
    for scope, subset in (("all", frame), ("screened", frame[frame.visibility == SCREENED])):
        parts.append(summarize(subset, groups).assign(scope=scope))
    return pd.concat(parts, ignore_index=True)
