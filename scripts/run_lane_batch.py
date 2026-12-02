"""Run the deployed lane detector on several videos in one go.

Default: the first 6 synthetic variants in ``data_linh/videos`` (60 s each),
with video tracking, writing comparison clips and a summary CSV.

Usage::

    .venv/bin/python scripts/run_lane_batch.py
    .venv/bin/python scripts/run_lane_batch.py --count 6 'data_linh/videos/nhan_tao_*.mp4'
"""

from __future__ import annotations

import argparse
import csv
from glob import glob
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import cv2  # noqa: E402
from run_lane_video import load, run  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patterns", nargs="*", help="File/glob; mặc định 6 clip nhân tạo đầu tiên")
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--no-tracking", action="store_true")
    parser.add_argument("--package", default="lane_curvature")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data_linh" / "output" / "batch")
    args = parser.parse_args()

    if args.patterns:
        videos = [Path(match) for pattern in args.patterns for match in sorted(glob(pattern))]
    else:
        videos = sorted((ROOT / "data_linh" / "videos").glob("nhan_tao_*.mp4"))
    videos = videos[:args.count]
    if not videos:
        raise SystemExit("Không có video nào để chạy.")

    detector = load(f"{args.package}.demo_plugin")
    cv2.setNumThreads(1)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for video in videos:
        suffix = "framewise" if args.no_tracking else "tracking"
        output = args.output_dir / f"{video.stem}_{suffix}.mp4"
        partial = output.with_suffix(".part.mp4")
        frames, elapsed = run(video, partial, detector, tracking=not args.no_tracking)
        partial.replace(output)
        try:
            output_name = str(output.relative_to(ROOT))
        except ValueError:
            output_name = str(output)
        row = {"video": video.name, "frames": frames,
               "ms_per_frame": round(elapsed / frames * 1000, 1),
               "compute_s": round(elapsed, 1),
               "size_mb": round(output.stat().st_size / 1e6, 1),
               "output": output_name}
        rows.append(row)
        print(f"{video.name}: {frames} frames, {row['ms_per_frame']} ms/frame -> {output.name}", flush=True)

    summary = args.output_dir / "batch_summary.csv"
    with summary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(summary)


if __name__ == "__main__":
    main()
