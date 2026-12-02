"""Tile every frame of a manifest into one JPEG grid."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import cv2
import numpy as np

from lane_curvature.data import load_samples

TIER_ORDER = {"near_straight": 0, "mild_curve": 1, "clear_curve": 2}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--split", default=None)
    parser.add_argument("--cols", type=int, default=18)
    parser.add_argument("--width", type=int, default=160)
    parser.add_argument("--height", type=int, default=90)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    if args.split:
        samples = load_samples(args.manifest, args.split, limit=args.limit or None)
    else:
        from lane_curvature.data import Sample
        import csv
        import json
        rows = list(csv.DictReader(args.manifest.open(encoding="utf-8-sig", newline="")))
        if args.limit:
            rows = rows[: args.limit]
        samples = []
        for row in rows:
            truth = np.asarray(json.loads(row["ego_x_640"]), dtype=float)
            samples.append(Sample(row["source_image"], args.manifest.parent / row["image"], row["split"],
                                  row["tier"], row["clip"], float(row["sagitta_px"]),
                                  row["visibility_status"], 1.0, truth))
    samples.sort(key=lambda sample: (TIER_ORDER.get(sample.tier, 99), sample.clip, sample.source))

    cols = max(1, args.cols)
    rows = math.ceil(len(samples) / cols)
    gap = 2
    canvas = np.full((rows * (args.height + gap) - gap, cols * (args.width + gap) - gap, 3), 24, np.uint8)
    for index, sample in enumerate(samples):
        tile = cv2.resize(sample.read_image(), (args.width, args.height), interpolation=cv2.INTER_AREA)
        row, col = divmod(index, cols)
        y = row * (args.height + gap)
        x = col * (args.width + gap)
        canvas[y:y + args.height, x:x + args.width] = tile
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.out), canvas, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"wrote {args.out}: {len(samples)} frames, {cols} cols, {canvas.shape[1]}x{canvas.shape[0]}")


if __name__ == "__main__":
    main()
