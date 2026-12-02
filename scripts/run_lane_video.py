"""Run the deployed lane detector on videos without the Tkinter viewer.

Same detector wiring as ``scripts/run_lane_demo.py`` (package ``lane_curvature``),
but the video is given on the command line and the annotated result is written
to ``data_linh/output/``; no file-picker dialog and no window.

Usage::

    .venv/bin/python scripts/run_lane_video.py data_linh/videos/culane_thang_60f.mp4
    .venv/bin/python scripts/run_lane_video.py --tracking data_linh/videos/*.mp4
"""

from __future__ import annotations

import argparse
from glob import glob
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lane_demo.plugins import load

HEADER = 32
BASELINE_COLOR = (74, 175, 255)
PROPOSED_COLOR = (162, 231, 77)


def labelled(image: np.ndarray, text: str, color: tuple[int, int, int]) -> np.ndarray:
    height, width = image.shape[:2]
    canvas = np.zeros((height + HEADER, width, 3), np.uint8)
    canvas[HEADER:] = image
    cv2.putText(canvas, text, (12, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1, cv2.LINE_AA)
    return canvas


def run(video: Path, output: Path, detector, *, tracking: bool) -> tuple[int, float]:
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise SystemExit(f"Không mở được video: {video}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not np.isfinite(fps) or fps <= 0:
        raise SystemExit(f"Video không có FPS hợp lệ: {video}")
    compare = detector.compare_video if tracking else detector.compare
    if compare is None:
        raise SystemExit(f"Package {detector.baseline_label!r} không hỗ trợ chế độ video.")
    proposed_label = (detector.video_proposed_label if tracking else None) or detector.proposed_label

    output.parent.mkdir(parents=True, exist_ok=True)
    writer = None
    frames = 0
    elapsed = 0.0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            started = time.perf_counter()
            comparison = compare(frame)
            elapsed += time.perf_counter() - started
            panels = np.hstack([
                labelled(comparison.baseline, detector.baseline_label, BASELINE_COLOR),
                labelled(comparison.proposed, proposed_label, PROPOSED_COLOR),
            ])
            if writer is None:
                size = panels.shape[1], panels.shape[0]
                writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
                if not writer.isOpened():
                    raise SystemExit(f"Không ghi được video: {output}")
            writer.write(panels)
            frames += 1
            if frames % 300 == 0:
                print(f"{video.name}: {frames} frames", flush=True)
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    if not frames:
        raise SystemExit(f"Video không có khung hình đọc được: {video}")
    return frames, elapsed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument("--tracking", action="store_true",
                        help="Dùng P bám vạch theo chuyển động thay cho P từng khung (mặc định của app)")
    parser.add_argument("--package", default="lane_curvature",
                        help="Package trong src/ có demo_plugin.py (mặc định: lane_curvature)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data_linh" / "output")
    args = parser.parse_args()

    cv2.setNumThreads(1)
    detector = load(f"{args.package}.demo_plugin")
    videos = [Path(match) for argument in args.videos
              for match in (sorted(glob(str(argument))) or [str(argument)])]
    for video in videos:
        if not video.is_file():
            raise SystemExit(f"Không thấy video: {video}")
        suffix = "tracking" if args.tracking else "framewise"
        output = args.output_dir / f"{video.stem}_{suffix}.mp4"
        frames, elapsed = run(video, output, detector, tracking=args.tracking)
        print(f"{output}: {frames} frames, {elapsed / frames * 1000:.1f} ms/frame, "
              f"{output.stat().st_size / 1e6:.1f} MB, {elapsed:.1f} s compute", flush=True)


if __name__ == "__main__":
    main()
