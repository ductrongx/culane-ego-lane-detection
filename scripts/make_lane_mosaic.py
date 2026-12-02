"""Tile several lane-comparison videos into one grid video.

Each input already contains B0 on the left and P on the right, so a 3×2 grid of
six 60 s variants gives one big frame to compare scenes side by side. Frames are
synchronised by index; the grid stops at the shortest input.

Usage::

    .venv/bin/python scripts/make_lane_mosaic.py
    .venv/bin/python scripts/make_lane_mosaic.py --cols 3 'data/video_output/batch/*_tracking.mp4'
"""

from __future__ import annotations

import argparse
from glob import glob
from pathlib import Path

import cv2
import numpy as np


def label(image: np.ndarray, text: str) -> np.ndarray:
    cv2.rectangle(image, (0, 0), (image.shape[1], 22), (12, 18, 25), -1)
    cv2.putText(image, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 230, 240), 1, cv2.LINE_AA)
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="*", type=Path)
    parser.add_argument("--cols", type=int, default=3)
    parser.add_argument("--tile-width", type=int, default=640)
    parser.add_argument("--output", type=Path, default=Path("data/video_output/batch/lane_demo_grid.mp4"))
    args = parser.parse_args()

    patterns = args.videos or [Path("data/video_output/batch/*_tracking.mp4")]
    paths = [Path(match) for pattern in patterns for match in (sorted(glob(str(pattern))) or [str(pattern)])]
    if not paths:
        raise SystemExit("Không có video đầu vào.")
    caps = [cv2.VideoCapture(str(path)) for path in paths]
    if not all(cap.isOpened() for cap in caps):
        raise SystemExit("Không mở được một trong các video.")
    fps = caps[0].get(cv2.CAP_PROP_FPS) or 25.0
    tile_w = args.tile_width
    tile_h = round(tile_w * 392 / 1280)
    rows = (len(paths) + args.cols - 1) // args.cols
    size = (tile_w * args.cols, tile_h * rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(args.output), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    if not writer.isOpened():
        raise SystemExit(f"Không ghi được {args.output}")

    frames = 0
    try:
        while True:
            tiles = []
            for path, cap in zip(paths, caps):
                ok, frame = cap.read()
                if not ok:
                    raise StopIteration
                tiles.append(label(cv2.resize(frame, (tile_w, tile_h), interpolation=cv2.INTER_AREA),
                                   path.stem))
            grid = np.zeros((size[1], size[0], 3), np.uint8)
            for index, tile in enumerate(tiles):
                row, column = divmod(index, args.cols)
                y, x = row * tile_h, column * tile_w
                grid[y:y + tile_h, x:x + tile_w] = tile
            writer.write(grid)
            frames += 1
    except StopIteration:
        pass
    finally:
        writer.release()
        for cap in caps:
            cap.release()

    if not frames:
        raise SystemExit("Không đọc được khung nào.")
    print(f"{args.output}: {frames} frames, {size[0]}x{size[1]}, {args.output.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
