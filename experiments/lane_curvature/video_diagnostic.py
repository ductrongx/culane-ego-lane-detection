"""Compare lane predictions on all video frames, with optional tracking."""

import argparse
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from shared import ROOT, read_config
from lane_curvature import b0, observe, proposed
from lane_curvature.features import ROWS, resize_image
from lane_curvature.proposed import endpoint_p
from lane_curvature.video import VideoLaneTracker
from lane_curvature.video_follow import PaintLaneTracker
from lane_demo.overlay import draw_lanes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--params", type=Path, help="Optional DEV configuration to compare with the deployed P")
    parser.add_argument("--tracking", action="store_true", help="Evaluate both trackers and draw the current one")
    parser.add_argument("--recover-yellow", action=argparse.BooleanOptionalAction, default=True,
                        help="Enable yellow-divider recovery in P video")
    parser.add_argument("--visible-points", type=Path, help="Optional CSV with frame, side, y, x in 640x360 coordinates")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    if args.output_dir is None:
        name = "video_tracking_compare" if args.tracking else "video_compare"
        args.output_dir = ROOT / "experiments/outputs/lane_demo" / name
    points = None
    if args.visible_points:
        points = pd.read_csv(args.visible_points)
        if "clip" in points:
            points = points[points["clip"] == args.video.stem]
        if points.empty:
            raise ValueError(f"No point labels for {args.video.stem}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    filename = "so_sanh_theo_doi_video.mp4" if args.tracking else "so_sanh_p_tung_khung.mp4"
    paths, latency = measure_video(args.video, args.output_dir / filename, read_config(args.params),
                                   tracking=args.tracking, recover_yellow=args.recover_yellow)
    summary = []
    for name, prediction in paths.items():
        displacement = np.abs(np.diff(np.asarray(prediction), axis=0))
        finite = np.isfinite(displacement)
        values = displacement[finite]
        body = displacement[:, :, ROWS >= 230]
        summary.append(dict(method=name, frames=len(prediction), evaluated_pairs=int(finite.any(axis=(1, 2)).sum()),
                            p95_movement_px=float(np.percentile(values, 95)) if values.size else np.nan,
                            transitions_over_15px=int((finite & (displacement > 15)).any(axis=(1, 2)).sum()),
                            body_transitions_over_15px=int((np.isfinite(body) & (body > 15)).any(axis=(1, 2)).sum())))
    table = pd.DataFrame(summary)
    table.to_csv(args.output_dir / "stability.csv", index=False)
    print(table.to_string(index=False))
    if points is not None:
        alignment = measure_visible_points(paths, points)
        alignment.to_csv(args.output_dir / "visible_alignment.csv", index=False)
        print(alignment.to_string(index=False))
    pipeline = "P video" if args.tracking else "framewise P"
    print(f"B0 plus {pipeline}: median {np.median(latency):.1f} ms/frame")


def measure_visible_points(paths, points):
    sides = points.side.map({"left": 0, "right": 1})
    rows = points.y.map(dict(zip(ROWS, range(len(ROWS)))))
    if sides.isna().any() or rows.isna().any() or (points.frame < 0).any():
        raise ValueError("Use left/right sides and coordinates on the evaluation rows.")
    results = []
    for name, prediction in paths.items():
        detected = np.array(prediction)[points.frame.to_numpy(), sides.to_numpy(), rows.to_numpy()]
        errors = np.abs(detected - points.x.to_numpy())
        for region in ("left", "right", "all"):
            values = errors if region == "all" else errors[points.side == region]
            if len(values):
                results.append(dict(method=name, side=region, points=len(values), covered=int(np.isfinite(values).sum()),
                                    mae_visible_px=np.nanmean(values), acc5=(values <= 5).mean()))
    return pd.DataFrame(results)


def measure_video(source, output, config, *, tracking=False, recover_yellow=True):
    capture = cv2.VideoCapture(str(source))
    labels = (("B0", "P framewise", "P video") if tracking else ("B0", "P endpoint", "P current"))
    paths = {name: [] for name in labels}
    if tracking:
        tracker = PaintLaneTracker(recover_yellow=recover_yellow, config=config)
        old = VideoLaneTracker()
        paths["P video old"] = []
    latency = []
    writer = None
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not capture.isOpened() or not np.isfinite(fps) or fps <= 0:
            raise ValueError(f"Cannot open video with a valid frame rate: {source}")
        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (1280, 240))
        if not writer.isOpened():
            raise ValueError(f"Cannot write comparison video: {output}")
        while (read := capture.read())[0]:
            image = resize_image(read[1])
            started = perf_counter()
            observed = observe(image)
            baseline = b0(observed)
            if tracking:
                tracked = tracker.update(image, observed, baseline)
                latency.append(1000 * (perf_counter() - started))
                framewise = proposed(observed, config).x
                lanes_by_label = (baseline, framewise, tracked)
                paths["P video old"].append(old.update(image, observed, baseline))
            else:
                current = proposed(observed, config).x
                latency.append(1000 * (perf_counter() - started))
                lanes_by_label = (baseline, endpoint_p(observed).x, current)
            panels = []
            for name, lanes, width, color in zip(
                labels, lanes_by_label, (426, 427, 427),
                ((74, 175, 255), (180, 188, 197), (162, 231, 77)),
            ):
                paths[name].append(lanes)
                panel = cv2.resize(draw_lanes(image, ROWS, lanes, color), (width, 240), interpolation=cv2.INTER_AREA)
                cv2.rectangle(panel, (0, 0), (width - 1, 32), (16, 21, 28), -1)
                cv2.putText(panel, name, (12, 22), cv2.FONT_HERSHEY_SIMPLEX, .61, (250, 250, 250), 1, cv2.LINE_AA)
                panels.append(panel)
            writer.write(np.hstack(panels))
        if not latency:
            raise ValueError("The video contains no decodable frames.")
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    return paths, latency


if __name__ == "__main__":
    main()
