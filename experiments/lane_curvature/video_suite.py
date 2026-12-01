"""Audit the two clear-light dashcam clips on every source frame."""

import argparse
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from shared import ROOT
from lane_curvature import b0, observe, proposed
from lane_curvature.features import ROWS, resize_image
from lane_curvature.video_follow import PaintLaneTracker
from lane_demo.overlay import draw_lanes


DEMO = ROOT / "experiments/outputs/lane_demo"
LABELS = ROOT / "experiments/lane_curvature"
CLIPS = {
    "duong_cong_10s": "udacity_demo_visible_points.csv",
    "duong_cong_sang_deu_10s": "clean_curve_visible_points.csv",
}


def run_clip(clip, output, include_framewise, compare_trackers, adaptive):
    capture = cv2.VideoCapture(str(DEMO / f"{clip}.mp4"))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not capture.isOpened() or fps <= 0:
        raise ValueError(f"Cannot read {clip}")
    tracker = PaintLaneTracker(adaptive=adaptive)
    previous = PaintLaneTracker(adaptive=False) if compare_trackers else None
    names = ["B0", "P video"]
    if previous is not None:
        names.insert(1, "P video previous")
    if include_framewise:
        names.insert(1, "P framewise")
    paths = {name: [] for name in names}
    times = []
    writer = None
    try:
        if compare_trackers:
            writer = cv2.VideoWriter(str(output / f"{clip}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                                     (424 * len(paths), 240))
            if not writer.isOpened():
                raise ValueError(f"Cannot write comparison for {clip}")
        while (read := capture.read())[0]:
            image = resize_image(read[1])
            start = perf_counter()
            observed = observe(image)
            baseline = b0(observed)
            current = tracker.update(image, observed, baseline)
            times.append((perf_counter() - start) * 1000.)
            curves = {"B0": baseline, "P video": current}
            if previous is not None:
                curves["P video previous"] = previous.update(image, observed, baseline)
            if include_framewise:
                curves["P framewise"] = proposed(observed).x
            panels = []
            for name in paths:
                paths[name].append(curves[name])
                if writer is not None:
                    color = (74, 175, 255) if name == "B0" else (150, 230, 80) if name == "P video" else (226, 182, 223)
                    panel = cv2.resize(draw_lanes(image, ROWS, curves[name], color), (424, 240))
                    cv2.rectangle(panel, (0, 0), (423, 30), (16, 21, 28), -1)
                    cv2.putText(panel, name, (10, 21), 0, .58, (250, 250, 250), 1, cv2.LINE_AA)
                    panels.append(panel)
            if writer is not None:
                writer.write(np.hstack(panels))
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    return {name: np.array(values) for name, values in paths.items()}, fps, np.median(times)


def score_clip(clip, paths, fps, points):
    rows, failures, details = [], [], []
    index = points.y.map(dict(zip(ROWS, range(len(ROWS))))).to_numpy()
    side = points.side.eq("right").astype(int).to_numpy()
    for method, curve in paths.items():
        estimate = curve[points.frame.to_numpy(), side, index]
        error = np.abs(estimate - points.x.to_numpy())
        details.append(points.assign(clip=clip, method=method, estimate=estimate, error=error))
        displacements = np.abs(np.diff(curve, axis=0))
        body = displacements[:, :, ROWS >= 230]
        valid = np.isfinite(displacements)
        movements = (displacements > 15.).any(axis=(1, 2))
        body_movements = (body > 15.).any(axis=(1, 2))
        rows.append(dict(clip=clip, method=method, frames=len(curve), fps=fps, points=len(error),
                         covered=np.isfinite(error).sum(), mae=np.nanmean(error), mae_cap50=np.nan_to_num(error, nan=50.).clip(max=50.).mean(),
                         acc5=(error <= 5.).mean(), jumps=movements.sum(), body_jumps=body_movements.sum(),
                         p95=np.percentile(displacements[valid], 95) if valid.any() else np.nan))
        for frame in np.flatnonzero(body_movements) + 1:
            failures.append(dict(clip=clip, method=method, frame=frame, second=frame / fps,
                                 body_shift_px=np.nanmax(body[frame - 1])))
    return rows, failures, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--framewise", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--adaptive", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--clip", choices=CLIPS, action="append")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summaries, events, details = [], [], []
    for clip in args.clip or CLIPS:
        points = pd.read_csv(LABELS / CLIPS[clip])
        if "clip" in points:
            points = points[points["clip"] == clip]
        paths, fps, latency = run_clip(clip, args.output_dir, args.framewise, args.compare, args.adaptive)
        rows, jumps, labeled = score_clip(clip, paths, fps, points)
        summaries.extend(rows)
        events.extend(jumps)
        details.extend(labeled)
        np.savez_compressed(args.output_dir / f"{clip}.npz", **paths)
        print(f"{clip}: {len(paths['B0'])} frames, B0 + P video {latency:.1f} ms/frame", flush=True)
    result = pd.DataFrame(summaries)
    result.to_csv(args.output_dir / "summary.csv", index=False)
    pd.DataFrame(events).to_csv(args.output_dir / "body_jumps.csv", index=False)
    pd.concat(details).to_csv(args.output_dir / "point_errors.csv", index=False)
    print(result.round(3).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
