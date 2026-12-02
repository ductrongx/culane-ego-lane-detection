"""Measure lane tracking on synthetic variants, split into straight and curve windows.

Each generated clip has 0–15 s and 30–45 s straight, 15–30 s and 45–60 s curved
(see ``scripts/make_lane_variants.py``). This script reports, per appearance and
per method (B0, P framewise, P video), the jitter inside each window so the
straight/curve behaviour can be compared without labels.

Usage::

    .venv/bin/python scripts/eval_lane_variants.py
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from make_lane_variants import APPEARANCES, lane_truth

from lane_curvature.baselines import b0
from lane_curvature.features import ROWS, observe, resize_image
from lane_curvature.proposed import proposed
from lane_curvature.video_follow import PaintLaneTracker

SPECS = {spec["name"]: spec for spec in APPEARANCES}
STRAIGHT = ((0.0, 15.0), (30.0, 45.0))
CURVE = ((15.0, 30.0), (45.0, 60.0))


def window(t: float) -> str:
    if any(start <= t < end for start, end in STRAIGHT):
        return "straight"
    if any(start <= t < end for start, end in CURVE):
        return "curve"
    return "edge"


def spec_for(video: Path) -> dict:
    for name, spec in SPECS.items():
        if name in video.stem:
            return spec
    raise SystemExit(f"Không khớp appearance cho {video.name}")


def evaluate(video: Path) -> list[dict]:
    spec = spec_for(video)
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise SystemExit(f"Không mở được video: {video}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    tracker = PaintLaneTracker()
    series = {"B0": [], "P framewise": [], "P video": []}
    times, truths = [], []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        image = resize_image(frame)
        observed = observe(image)
        baseline = b0(observed)
        current = proposed(observed).x
        tracked = tracker.update(image, observed, baseline)
        series["B0"].append(baseline)
        series["P framewise"].append(current)
        series["P video"].append(tracked)
        times.append(len(times) / fps)
        truths.append(lane_truth(len(truths), spec))
    capture.release()
    times = np.asarray(times)
    truths = np.asarray(truths)
    labels = np.asarray([window(t) for t in times])
    transition_labels = labels[1:]
    rows = []
    for method, lanes in series.items():
        lanes = np.asarray(lanes)
        body = np.abs(np.diff(lanes, axis=0))[:, :, ROWS >= 230]
        valid = np.isfinite(body)
        per_frame = np.where(valid, body, -1).max(axis=(1, 2))
        for label in ("straight", "curve"):
            inside = transition_labels == label
            values = body[inside][np.isfinite(body[inside])]
            jumps = per_frame[inside]
            frames = labels == label
            within = np.abs(lanes - truths) <= 5
            acc5 = float(np.nanmean(within[frames])) if frames.any() else np.nan
            rows.append({"video": video.name, "method": method, "window": label,
                         "transitions": int(inside.sum()),
                         "p95_px": round(float(np.percentile(values, 95)), 1) if values.size else np.nan,
                         "jumps15": int((jumps > 15).sum()),
                         "missing_pct": round(float(100 * np.mean(~np.isfinite(lanes[frames]))), 2),
                         "acc5": round(acc5, 3)})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="*", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data_linh" / "output")
    parser.add_argument("--workers", type=int, default=1, help="Số tiến trình chạy song song")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    videos = args.videos or sorted((ROOT / "data_linh" / "videos").glob("nhan_tao_*.mp4"))
    if not videos:
        raise SystemExit("Không có video nhân tạo nào.")
    rows = []
    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for video, result in zip(videos, pool.map(evaluate, videos)):
                rows.extend(result)
                print(video.name, flush=True)
    else:
        for video in videos:
            rows.extend(evaluate(video))
            print(video.name, flush=True)
    frame = pd.DataFrame(rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / "nhan_tao_straight_vs_curve.csv"
    frame.to_csv(output, index=False)
    print(frame.pivot_table(index=["method", "window"], values=["p95_px", "jumps15", "missing_pct", "acc5"],
                            aggfunc="mean").round(1).to_string())
    print(output)


if __name__ == "__main__":
    main()
