"""E4: compare real curvature strata and a paired, controlled curvature sweep."""

import json

import cv2
import numpy as np
import pandas as pd

from shared import (SCREENED, arguments, compare, draw_comparison, plt, read_config, save_plot,
                    score, summarize)
from lane_curvature import ROWS, observe
from lane_curvature.features import BLOCKS, SEARCH_ROWS, SIZE, T


LEVELS = (0, 4, 8, 12, 16, 20, 24, 32)
REAL_EDGES = (0, 1.5, 3.5, 5, 8, 12, 20, np.inf)
ACC_FLOOR = .75
BASE_CLIPS = 20
MIN_REAL_CLIPS = 10


def main():
    args, samples = arguments("e4", "eval")
    config = read_config(args.params)
    real = [sample for sample in samples if sample.visibility == SCREENED]
    if not real:
        raise ValueError("E4 requires EVAL samples that passed the initial visibility screen")
    real_rows = [entry for sample in real for entry in measure(sample, sample.read_image(), sample.truth, config)]
    real_frame = pd.DataFrame(real_rows)
    real_frame["range_px"] = pd.cut(real_frame.sagitta_px, REAL_EDGES, right=False)
    real_frame.to_csv(args.output_dir / "real_per_image.csv", index=False)
    real_summary = with_diagnostics(real_frame, ["range_px", "method"])
    real_summary.to_csv(args.output_dir / "real_summary.csv", index=False)

    base = select_base_frames(real)
    if not base:
        raise ValueError("E4 requires near-straight EVAL base frames")
    controlled_rows = []
    for sample in base:
        image = sample.read_image()
        for level in LEVELS:
            warped, truth = impose_bend(image, sample.truth, level)
            controlled_rows.extend(measure(sample, warped, truth, config, level=level))
    controlled = pd.DataFrame(controlled_rows)
    controlled.to_csv(args.output_dir / "controlled_per_image.csv", index=False)
    control_summary = with_diagnostics(controlled, ["added_sagitta_px", "method"])
    control_summary.to_csv(args.output_dir / "controlled_summary.csv", index=False)
    breakpoint = first_breakpoint(control_summary)
    info = {
        "acc5_floor": ACC_FLOOR,
        "consecutive_levels_below_floor": 2,
        "controlled_base_clips": len(base),
        "controlled_first_p_break_px": breakpoint,
        "max_real_sagitta_px": max(sample.sagitta for sample in real),
        "real_supported_bins": [str(value) for value in real_summary.loc[
            (real_summary.method == "P") & (real_summary.clips >= MIN_REAL_CLIPS), "range_px"]],
    }
    (args.output_dir / "breakpoint.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(info, indent=2), flush=True)
    plot_sweep(real_summary, control_summary, args.output_dir)
    plot_examples(base[0], config, breakpoint, args.output_dir)


def select_base_frames(samples):
    selected = {}
    eligible = sorted((sample for sample in samples if sample.tier == "near_straight"),
                      key=lambda sample: (-sample.min_paint, sample.source))
    for sample in eligible:
        selected.setdefault(sample.clip, sample)
        if len(selected) == BASE_CLIPS:
            break
    return list(selected.values())


def impose_bend(image, truth, level):
    slope = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    signed = -level if slope < 0 else level
    cols, rows = np.meshgrid(np.arange(SIZE[0], dtype=np.float32), np.arange(SIZE[1], dtype=np.float32))
    shift = np.interp(rows[:, 0], ROWS, signed * (T**2 - 1), left=0., right=0.)
    mapped = (cols - shift[:, None]).astype(np.float32)
    warped = cv2.remap(image, mapped, rows, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return warped, truth + signed * (T**2 - 1)


def measure(sample, image, truth, config, *, level=None):
    observed = observe(image)
    estimates, chosen = compare(observed, config)
    actual = abs(np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2])
    guide_error = np.abs(observed.guides[:, SEARCH_ROWS] - truth[:, SEARCH_ROWS])
    diagnostics = dict(actual_sagitta_px=float(actual), guide_outside_window=float((guide_error > 13).mean()),
                       min_supported_bands=min(np.unique(BLOCKS[lane.rows]).size for lane in observed.points))
    if level is not None:
        diagnostics["added_sagitta_px"] = level
    return [score(sample, name, pred, truth=truth, selected_model=chosen.model if name == "P" else "", **diagnostics)
            for name, pred in estimates.items()]


def with_diagnostics(frame, groups):
    result = summarize(frame, groups)
    diagnostics = frame.groupby(groups, sort=False, observed=True)[
        ["actual_sagitta_px", "guide_outside_window", "min_supported_bands"]].mean().reset_index()
    return result.merge(diagnostics, on=groups)


def first_breakpoint(summary):
    values = summary[summary.method == "P"].sort_values("added_sagitta_px")
    levels = list(values.added_sagitta_px)
    below = list(values.acc5 < ACC_FLOOR)
    return next((int(levels[i]) for i in range(len(levels) - 1) if below[i] and below[i + 1]), None)


def plot_sweep(real, controlled, output_dir):
    figure, (axes_real, axes_control) = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    for method in ("B0", "B1", "P"):
        real_method = real[real.method == method].sort_values("range_px")
        supported = real_method[real_method.clips >= MIN_REAL_CLIPS]
        sparse = real_method[real_method.clips < MIN_REAL_CLIPS]
        plot = axes_real.plot(supported.actual_sagitta_px, supported.acc5 * 100, marker="o", label=method)[0]
        axes_real.scatter(sparse.actual_sagitta_px, sparse.acc5 * 100, color=plot.get_color(), marker="x")
        control_method = controlled[controlled.method == method].sort_values("added_sagitta_px")
        axes_control.plot(control_method.added_sagitta_px, control_method.acc5 * 100,
                          color=plot.get_color(), marker="o", label=method)
    axes_real.set(xlabel="Mean real sagitta in bin (px)", title="Real EVAL | × denotes fewer than 10 clips")
    axes_control.set(xlabel="Added centerline sagitta (px)", title="Controlled EVAL | same source frames")
    for axis in (axes_real, axes_control):
        axis.set(ylabel="Acc@5 (%)", ylim=(0, 100))
        axis.axhline(ACC_FLOOR * 100, color="#565656", linestyle="--", linewidth=1)
        axis.legend(frameon=False)
    save_plot(figure, output_dir / "curvature_sweep.png")


def plot_examples(sample, config, breakpoint, output_dir):
    image = sample.read_image()
    figure, axes = plt.subplots(1, 3, figsize=(11, 2.5), layout="constrained")
    middle = 16 if breakpoint is None else max(LEVELS[1], breakpoint)
    for axis, level in zip(axes, (0, middle, LEVELS[-1])):
        warped, truth = impose_bend(image, sample.truth, level)
        estimates, chosen = compare(observe(warped), config)
        measured = score(sample, "P", estimates["P"], truth=truth)
        draw_comparison(axis, warped, truth, estimates["P"], "P", f"+{level}px | {chosen.model} | {measured['acc5']:.0%}")
    figure.suptitle("Controlled change on one EVAL image | dashed cyan = annotation")
    save_plot(figure, output_dir / "paired_example.png")


if __name__ == "__main__":
    main()
