"""Compare classical image-processing lane detectors on the same EVAL split."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ha.baseline import hough_baseline
from ha.proposed import hyperbola_ransac
from hao_lane_detection.proposed import create_v02, predict as hao_predict
from lane_curvature.baselines import b0, b1
from lane_curvature.data import load_samples
from lane_curvature.features import ROWS, observe
from lane_curvature.metrics import lane_metrics
from lane_curvature.proposed import proposed
from linh_.method import DEFAULT_CONFIG, HYPERBOLA_CONFIG, P_CONFIG, select

KEYS = ("acc5", "left_acc5", "right_acc5", "mae_cap50", "missing", "endpoint_cap50",
        "far_endpoint_cap50", "near_endpoint_cap50")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("data_2/manifest.csv"))
    parser.add_argument("--split", default="eval")
    parser.add_argument("--out", type=Path, default=Path("experiments/linh/full"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--visualize", action="store_true")
    parser.add_argument("--min-brightness", type=float, default=0.0)
    parser.add_argument("--clean-only", action="store_true")
    return parser.parse_args()


def aggregate(rows: list[dict]) -> dict[str, float]:
    return {key: float(np.mean([row[key] for row in rows])) for key in KEYS}


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_example(sample, predictions: dict[str, np.ndarray], path: Path) -> None:
    image = sample.read_image()[:, :, ::-1]
    figure, axis = plt.subplots(1, 1, figsize=(11, 5.8))
    axis.imshow(image)
    axis.plot(sample.truth[0], ROWS, color="lime", linewidth=2.4, label="GT left")
    axis.plot(sample.truth[1], ROWS, color="lime", linewidth=2.4, linestyle="--", label="GT right")
    colors = {"b0": "orange", "p": "dodgerblue", "ha_hyperbola": "magenta", "hao_v02": "red"}
    for name, curves in predictions.items():
        if name not in colors:
            continue
        axis.plot(curves[0], ROWS, color=colors[name], linewidth=1.6, label=f"{name} left")
        axis.plot(curves[1], ROWS, color=colors[name], linewidth=1.6, linestyle="--", label=f"{name} right")
    axis.set_xlim(0, 640)
    axis.set_ylim(360, 190)
    axis.legend(loc="upper right", fontsize=7, ncol=2)
    axis.set_title(sample.source)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def main() -> None:
    args = parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    samples = load_samples(args.manifest, args.split, limit=None)
    if args.clean_only:
        samples = [sample for sample in samples if sample.visibility == "auto_pass_needs_review"]
    if args.min_brightness:
        kept = []
        for sample in samples:
            image = cv2.imread(str(sample.image), cv2.IMREAD_GRAYSCALE)
            if image is not None and float(image.mean()) > args.min_brightness:
                kept.append(sample)
        samples = kept
    if args.limit:
        samples = samples[: args.limit]
    if not samples:
        raise ValueError("No samples after clean filter")
    print(f"clean filter: {len(samples)} samples", flush=True)
    hao = create_v02()
    rows = []
    example = None
    for index, sample in enumerate(samples, 1):
        image = sample.read_image()
        observations = observe(image)
        p_curve = proposed(observations, P_CONFIG).x
        b1_curve = b1(observations)
        ha_curve = hyperbola_ransac(image, cfg=HYPERBOLA_CONFIG)
        chosen, _, _, _ = select(observations, image, p=p_curve, ha=ha_curve,
                                 b1_curve=b1_curve, config=DEFAULT_CONFIG)
        predictions = {
            "b0": b0(observations),
            "b1": b1_curve,
            "p": p_curve,
            "ha_hough": hough_baseline(image),
            "ha_hyperbola": ha_curve,
            "hao_v02": hao_predict(hao.observe(image)),
            "linh_selector": chosen,
        }
        for method, curves in predictions.items():
            rows.append({
                "method": method,
                "source": sample.source,
                "tier": sample.tier,
                **lane_metrics(sample.truth, curves),
            })
        if example is None and sample.tier == "clear_curve":
            example = (sample, predictions)
        if index % 25 == 0:
            print(f"{index}/{len(samples)}", flush=True)

    write_csv(args.out / "metrics.csv", rows)
    summary = []
    for method in ("b0", "b1", "p", "ha_hough", "ha_hyperbola", "hao_v02", "linh_selector"):
        selected = [row for row in rows if row["method"] == method]
        if not selected:
            continue
        summary.append({"method": method, **aggregate(selected)})
    write_csv(args.out / "summary.csv", summary)
    print("method          acc5    left   right   mae50  endpoint  far    near   missing")
    for row in summary:
        print(f"{row['method']:14s} {row['acc5']:.4f} {row['left_acc5']:.4f} {row['right_acc5']:.4f} "
              f"{row['mae_cap50']:6.2f} {row['endpoint_cap50']:7.2f} {row['far_endpoint_cap50']:6.2f} "
              f"{row['near_endpoint_cap50']:6.2f} {row['missing']:.4f}")

    by_tier = []
    for tier in ("near_straight", "mild_curve", "clear_curve"):
        for method in ("b0", "b1", "p", "ha_hough", "ha_hyperbola", "hao_v02", "linh_selector"):
            selected = [row for row in rows if row["method"] == method and row["tier"] == tier]
            if selected:
                by_tier.append({"method": method, "tier": tier, **aggregate(selected)})
    write_csv(args.out / "by_tier.csv", by_tier)

    if args.visualize and example is not None:
        plot_example(example[0], example[1], args.out / "comparison.png")
        print(f"wrote {args.out / 'comparison.png'}", flush=True)


if __name__ == "__main__":
    main()
