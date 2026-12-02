"""Render Original | B0 | Linh for every clean EVAL frame."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from lane_curvature.baselines import b0
from lane_curvature.data import load_samples
from lane_curvature.features import ROWS, observe
from lane_demo.overlay import draw_lanes
from linh_.method import select

TIER_ORDER = {"near_straight": 0, "mild_curve": 1, "clear_curve": 2}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("datasets_2.1/culane_clean/manifest.csv"))
    parser.add_argument("--split", default="eval")
    parser.add_argument("--output", type=Path, default=Path("experiments/linh/culane_clean_compare.mp4"))
    parser.add_argument("--fps", type=float, default=5.0)
    args = parser.parse_args()

    samples = load_samples(args.manifest, args.split)
    samples.sort(key=lambda sample: (TIER_ORDER.get(sample.tier, 99), sample.clip, sample.source))
    writer = cv2.VideoWriter(str(args.output), cv2.VideoWriter_fourcc(*"mp4v"), args.fps, (1440, 270))
    if not writer.isOpened():
        raise SystemExit(f"Cannot open {args.output}")
    for index, sample in enumerate(samples, 1):
        image = sample.read_image()
        observations = observe(image)
        baseline = draw_lanes(image, ROWS, b0(observations), (74, 175, 255))
        prediction = draw_lanes(image, ROWS, select(observations, image)[0], (162, 231, 77))
        panels = []
        for panel, label in ((image.copy(), "Original"), (baseline, "B0"), (prediction, "Linh selector")):
            cv2.putText(panel, label, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, .7,
                        (255, 255, 255), 2, cv2.LINE_AA)
            panels.append(cv2.resize(panel, (480, 270), interpolation=cv2.INTER_AREA))
        writer.write(np.hstack(panels))
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)
    writer.release()
    print(f"wrote {args.output} ({len(samples)} frames @ {args.fps:g} fps)")


if __name__ == "__main__":
    main()
