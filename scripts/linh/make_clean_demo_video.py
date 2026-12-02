"""Render a manifest into an MP4 that Lane Demo can open."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from lane_curvature.data import load_samples


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--split", default="eval")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fps", type=float, default=5.0)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    samples = load_samples(args.manifest, args.split, limit=args.limit or None)
    tier_order = {"near_straight": 0, "mild_curve": 1, "clear_curve": 2}
    samples.sort(key=lambda sample: (tier_order.get(sample.tier, 99), sample.clip, sample.source))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(args.output), cv2.VideoWriter_fourcc(*"mp4v"), args.fps, (640, 360))
    if not writer.isOpened():
        raise SystemExit(f"Cannot open {args.output}")
    for index, sample in enumerate(samples, 1):
        frame = sample.read_image()
        cv2.putText(frame, f"{sample.tier}  {index}/{len(samples)}", (10, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2, cv2.LINE_AA)
        writer.write(frame)
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)
    writer.release()
    print(f"wrote {args.output} ({len(samples)} frames @ {args.fps:g} fps)")


if __name__ == "__main__":
    main()
