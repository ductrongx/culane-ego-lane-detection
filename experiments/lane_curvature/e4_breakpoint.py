"""E4: compare real curvature strata and a paired, controlled curvature sweep."""

import json

import cv2
import numpy as np
import pandas as pd

from shared import (SCREENED, arguments, compare, draw_comparison, plt, read_config, save_plot,
                    score, summarize)
from lane_curvature import ROWS, observe
from lane_curvature.features import SEARCH_ROWS, SIZE, T, WIDE_ROWS
from lane_curvature.proposed import endpoint_p, ridge_pair


LEVELS = (0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56)
REAL_EDGES = (0, 1.5, 3.5, 5, 8, 12, 20, np.inf)
ACC_FLOOR = .75
BASE_CLIPS = 20
MIN_REAL_CLIPS = 10
MIN_VISIBLE_POINTS = 9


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
        raise ValueError("E4 requires near-straight EVAL frames with both markings supported")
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
    max_bend = max(config.bend_limit, config.curve_limit)
    predicted_endpoint = max_bend + 5 / (1 - np.mean(T**2))
    info = {
        "acc5_floor": ACC_FLOOR,
        "consecutive_levels_below_floor": 2,
        "controlled_base_clips": len(base),
        "controlled_first_p_break_px": breakpoint,
        "controlled_first_break_by_method_px": {
            method: first_breakpoint(control_summary, method) for method in control_summary.method.unique()
        },
        "controlled_initial_p_below_floor": bool(control_summary.query("method == 'P' and added_sagitta_px == 0").acc5.iloc[0] < ACC_FLOOR),
        "bend_limit_px": max_bend,
        "conservative_bend_limit_px": config.bend_limit,
        "ideal_endpoint_failure_sagitta_px": float(predicted_endpoint),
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
        if sample.clip in selected:
            continue
        observed = observe(sample.read_image())
        # Fix evidence before applying the warp, independently of final Acc@5.
        support = [np.count_nonzero(np.abs(lane.x - truth[lane.rows]) <= 5)
                   for lane, truth in zip(observed.points, sample.truth)]
        if min(support) < MIN_VISIBLE_POINTS:
            continue
        selected[sample.clip] = sample
        if len(selected) == BASE_CLIPS:
            break
    return list(selected.values())


def impose_bend(image, truth, level):
    slope = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    signed = -level if slope < 0 else level
    cols, rows = np.meshgrid(np.arange(SIZE[0], dtype=np.float32), np.arange(SIZE[1], dtype=np.float32))
    image_y = np.clip(rows[:, 0], WIDE_ROWS[0], ROWS[-1])
    image_t = 2 * (image_y - ROWS[0]) / (ROWS[-1] - ROWS[0]) - 1
    shift = signed * (image_t**2 - 1)
    mapped = (cols - shift[:, None]).astype(np.float32)
    warped = cv2.remap(image, mapped, rows, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return warped, truth + signed * (T**2 - 1)


def measure(sample, image, truth, config, *, level=None):
    observed = observe(image)
    estimates, chosen = compare(observed, config)
    endpoint = endpoint_p(observed)
    estimates["P_endpoint"] = endpoint.x
    if config.stripe_mix:
        estimates["P_ridge"] = ridge_pair(observed, config).x
    actual = abs(np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2])
    guide_error = np.abs(observed.guides[:, SEARCH_ROWS] - truth[:, SEARCH_ROWS])
    max_bend = max(config.bend_limit, config.curve_limit)
    active_limit = config.curve_limit if chosen.model == "supported_curve" else config.bend_limit
    diagnostics = dict(actual_sagitta_px=float(actual), guide_outside_window=float((guide_error > 13).mean()),
                       p_abs_bend_px=abs(chosen.bend),
                       p_at_bend_limit=abs(chosen.bend) >= active_limit - .5,
                       p_ideal_endpoint_px=ideal_endpoint_error(truth, max_bend))
    if level is not None:
        diagnostics["added_sagitta_px"] = level
    return [score(sample, name, pred, truth=truth, selected_model=chosen.model if name == "P" else "",
                  pair_verified=name == "P" and chosen.pair_verified,
                  stripe_verified=name == "P" and chosen.stripe_verified,
                  direction_verified=name == "P" and chosen.direction_verified,
                  far_corrected=name == "P" and chosen.far_corrected, **diagnostics)
            for name, pred in estimates.items()]


def ideal_endpoint_error(truth, bend_limit):
    """Endpoint residual of the least-squares model given every label point."""
    bend = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    bend = np.clip(bend, -bend_limit, bend_limit)
    quadratic = bend * (T**2 - 1)
    coefficients = np.polynomial.polynomial.polyfit(T, (truth - quadratic).T, 1)
    predicted = np.polynomial.polynomial.polyval(T, coefficients) + quadratic
    return float(np.abs(predicted[:, [0, -1]] - truth[:, [0, -1]]).max())


def with_diagnostics(frame, groups):
    result = summarize(frame, groups)
    diagnostics = frame.groupby(groups, sort=False, observed=True)[
        ["actual_sagitta_px", "guide_outside_window", "p_abs_bend_px", "p_at_bend_limit",
         "p_ideal_endpoint_px"]].mean().reset_index()
    return result.merge(diagnostics, on=groups)


def first_breakpoint(summary, method="P"):
    values = summary[summary.method == method].sort_values("added_sagitta_px")
    levels = list(values.added_sagitta_px)
    below = list(values.acc5 < ACC_FLOOR)
    return next((int(levels[i]) for i in range(len(levels) - 1) if below[i] and below[i + 1]), None)


def plot_sweep(real, controlled, output_dir):
    figure, (axes_real, axes_control) = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
    for method in ("B0", "B1", "P_endpoint", "P_ridge", "P"):
        if method not in set(controlled.method):
            continue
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
    figure, axes = plt.subplots(3, 4, figsize=(14, 5), layout="constrained")
    previous = "P_ridge" if config.stripe_mix else "P_endpoint"
    for panels, level in zip(axes, (0, breakpoint or 8, 20)):
        warped, truth = impose_bend(image, sample.truth, level)
        observed = observe(warped)
        estimates, _ = compare(observed, config)
        estimates[previous] = ridge_pair(observed, config).x if config.stripe_mix else endpoint_p(observed).x
        for axis, method in zip(panels, ("B0", "B1", previous, "P")):
            measured = score(sample, method, estimates[method], truth=truth)
            draw_comparison(axis, warped, truth, estimates[method], method,
                            f"+{level}px | {method} | Acc@5 {measured['acc5']:.0%}")
    figure.suptitle("First qualifying E4 clip | dashed cyan = warped annotation")
    save_plot(figure, output_dir / "paired_example.png")


if __name__ == "__main__":
    main()
