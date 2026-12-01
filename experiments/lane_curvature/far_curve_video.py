"""Compare the prior and refined P on the same annotated source frames."""

import argparse
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from shared import ROOT, read_config
from lane_curvature import b0, observe, proposed
from lane_curvature.far_curve import refine_far
from lane_curvature.features import ROWS, resize_image
from lane_demo.overlay import draw_lanes


METHODS = ("B0", "P previous", "P refined")


def render(source, output, config):
    before = replace(config, far_join=0)
    writer = None
    capture = cv2.VideoCapture(str(source))
    paths = []
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not capture.isOpened() or not np.isfinite(fps) or fps <= 0:
            raise ValueError(f"Unable to read {source}")
        writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), fps, (1280, 240))
        if not writer.isOpened():
            raise ValueError(f"Unable to write {output}")
        while (frame := capture.read())[0]:
            image = resize_image(frame[1])
            observed = observe(image)
            baseline = b0(observed)
            prior = proposed(observed, before).x
            current = refine_far(prior, image, config.far_join, config.far_margin)
            lanes = (baseline, prior, current)
            paths.append(lanes)
            panels = []
            for name, boundary, color, width in zip(METHODS, lanes, ((74, 175, 255), (200, 193, 213), (162, 231, 77)),
                                                    (426, 427, 427)):
                panel = cv2.resize(draw_lanes(image, ROWS, boundary, color), (width, 240), interpolation=cv2.INTER_AREA)
                cv2.rectangle(panel, (0, 0), (width - 1, 31), (16, 21, 28), -1)
                cv2.putText(panel, name, (12, 22), cv2.FONT_HERSHEY_SIMPLEX, .60, (250, 250, 250), 1, cv2.LINE_AA)
                panels.append(panel)
            writer.write(np.hstack(panels))
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    if not paths:
        raise ValueError("No decodable frames")
    return np.array(paths), fps


def assess(paths, points, fps):
    side = points.side.map({"left": 0, "right": 1}).to_numpy()
    height = points.y.map(dict(zip(ROWS, range(len(ROWS))))).to_numpy()
    if not np.isfinite(side).all() or not np.isfinite(height).all() or not points.frame.between(0, len(paths) - 1).all():
        raise ValueError("Labels must point to valid source frames, rows and sides.")
    records = []
    values = []
    for index, name in enumerate(METHODS):
        estimate = paths[points.frame, index, side, height]
        details = points.assign(method=name, predicted_x=estimate, error_px=np.abs(estimate - points.x))
        records.append(details)
        for period, keep in (("all", np.ones(len(points), bool)), ("4-8s", points.frame.div(fps).between(4, 8))):
            for zone, rows in (("all", ROWS), ("far", [220]), ("middle", [245, 270]), ("near", [295, 315])):
                errors = details.loc[keep & points.y.isin(rows), "error_px"]
                values.append(dict(method=name, period=period, zone=zone, points=len(errors),
                                   covered=errors.notna().sum(), mae_px=errors.mean(), acc5=(errors <= 5).mean()))
    return pd.concat(records, ignore_index=True), pd.DataFrame(values)


def shape_at_far_end(details):
    rows = []
    for (method, frame, side), group in details.groupby(["method", "frame", "side"]):
        ordered = group.sort_values("y")
        if ordered.y.iloc[0] != 220 or len(ordered) < 4:
            continue
        fraction = (ordered.y - ordered.y.iloc[0]) / (ordered.y.iloc[-1] - ordered.y.iloc[0])
        x = ordered[["x", "predicted_x"]].to_numpy()
        chord = x[0] + fraction.to_numpy()[:, None] * (x[-1] - x[0])
        actual, predicted = np.abs(x - chord).max(axis=0)
        rows.append(dict(method=method, frame=frame, side=side, truth_sagitta_px=actual,
                         predicted_sagitta_px=predicted))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    demo = ROOT / "experiments/outputs/lane_demo"
    parser.add_argument("--video", type=Path, default=demo / "duong_cong_sang_deu_10s.mp4")
    parser.add_argument("--points", type=Path, default=ROOT / "experiments/lane_curvature/clean_curve_visible_points.csv")
    parser.add_argument("--params", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=demo / "clean_curve_far_refinement")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    points = pd.read_csv(args.points)
    points = points[points["clip"] == args.video.stem]
    if points.empty:
        raise ValueError(f"No reference points for {args.video.stem}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    paths, fps = render(args.video, args.output_dir / "B0_P_cu_P_moi.mp4", read_config(args.params))
    details, summary = assess(paths, points, fps)
    details.to_csv(args.output_dir / "point_errors.csv", index=False)
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    shape_at_far_end(details).to_csv(args.output_dir / "far_shape.csv", index=False)
    movements = np.abs(np.diff(paths, axis=0))
    stability = []
    for method, movement in zip(METHODS, movements.transpose(1, 0, 2, 3)):
        stability.append(dict(method=method, transitions=len(movement),
                              far_over_15px=(movement[:, :, ROWS < 240] > 15).any(axis=(1, 2)).sum(),
                              body_over_15px=(movement[:, :, ROWS >= 240] > 15).any(axis=(1, 2)).sum()))
    pd.DataFrame(stability).to_csv(args.output_dir / "stability.csv", index=False)
    print(f"{len(paths)} frames at {fps:g} FPS", flush=True)
    print(summary.round(3).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
