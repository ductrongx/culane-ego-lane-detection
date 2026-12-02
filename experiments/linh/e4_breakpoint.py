"""E4: push curvature beyond the real EVAL range until the selector breaks.

Two views are reported:
* real EVAL, in finer sagitta bins, with a minimum of 10 clips per plotted bin;
* a paired controlled sweep that bends the same 20 near-straight frames by a
  known additional centreline sagitta, so C is the only varying factor.

The prediction (written before this script ran) is in
``PREDICTION.md``/README: the selector switches to P above the 3.5 px gate,
P saturates at its 16 px bend limit, and the hyperbola fallback extends the
usable range to about its 25 px k_max.  First break is predicted at 16 px.
"""

from __future__ import annotations

import json

import cv2
import numpy as np
import pandas as pd

from shared import (PALETTE, arguments, draw_frame, draw_lanes, plt, read_locked,
                    save_json, save_plot, score)
from ha.proposed import HyperbolaConfig, hyperbola_ransac
from lane_curvature.baselines import b0, b1
from lane_curvature.features import ROWS, SIZE, T, WIDE_ROWS, observe
from lane_curvature.proposed import PConfig, proposed
from linh_.method import select

LEVELS = (0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 56)
REAL_EDGES = (0.0, 1.0, 2.0, 3.5, 5.0, 8.0, 12.0, 20.0, np.inf)
ACC_FLOOR = 0.75
BASE_CLIPS = 20
MIN_REAL_CLIPS = 10
MIN_VISIBLE_POINTS = 8
BASE_B0_ACC = 0.85


def main() -> None:
    args, samples = arguments("e4", "eval")
    selector, p_config, ha_config = read_locked(args.params)

    real_rows = []
    for index, sample in enumerate(samples, 1):
        real_rows.extend(measure(sample, sample.read_image(), sample.truth, selector,
                                 p_config, ha_config))
        if index % 50 == 0:
            print(f"real {index}/{len(samples)}", flush=True)
    real = pd.DataFrame(real_rows)
    real["range_px"] = pd.cut(real.sagitta_px, REAL_EDGES, right=False)
    real.to_csv(args.output_dir / "real_per_image.csv", index=False)
    real_summary = summarize(real, ["range_px", "method"])
    real_summary.to_csv(args.output_dir / "real_summary.csv", index=False)

    base = select_base_frames(samples)
    if not base:
        raise ValueError("E4 needs near-straight frames with strong paint support")
    controlled_rows = []
    for sample in base:
        image = sample.read_image()
        for level in LEVELS:
            warped, truth = impose_bend(image, sample.truth, level)
            controlled_rows.extend(measure(sample, warped, truth, selector, p_config, ha_config,
                                           level=level))
    controlled = pd.DataFrame(controlled_rows)
    controlled.to_csv(args.output_dir / "controlled_per_image.csv", index=False)
    control_summary = summarize(controlled, ["added_sagitta_px", "method"])
    control_summary.to_csv(args.output_dir / "controlled_summary.csv", index=False)

    observed = {method: first_breakpoint(control_summary, method)
                for method in control_summary.method.unique()}
    endpoint_break = first_endpoint_break(control_summary, "Linh")
    predicted_break = int(p_config.bend_limit)
    info = {
        "prediction_written_before_run": True,
        "prediction": {
            "selector_gate_px": selector.curve_threshold,
            "p_bend_limit_px": int(p_config.bend_limit),
            "hyperbola_k_max_px": HyperbolaConfig().k_max,
            "predicted_first_break_px": predicted_break,
            "predicted_usable_range_px": [predicted_break, HyperbolaConfig().k_max],
        },
        "observed": {
            "acc_floor": ACC_FLOOR,
            "two_consecutive_levels": True,
            "first_break_px": observed,
            "linh_first_endpoint_over_10px_px": endpoint_break,
        },
        "delta_first_break_px": (None if observed.get("Linh") is None
                                 else observed["Linh"] - predicted_break),
        "controlled_base_clips": len(base),
        "real_supported_bins": [
            str(value) for value in real_summary.loc[
                (real_summary.method == "Linh") & (real_summary.clips >= MIN_REAL_CLIPS), "range_px"]
        ],
        "max_real_sagitta_px": float(real.sagitta_px.max()),
        "controlled_tiers": LEVELS,
    }
    save_json(info, args.output_dir / "breakpoint.json")
    print(json.dumps(info, indent=2, ensure_ascii=False), flush=True)
    plot_sweep(real_summary, control_summary, args.output_dir)
    plot_example(base[0], selector, p_config, ha_config, observed.get("Linh"), args.output_dir)


def select_base_frames(samples) -> list:
    selected = {}
    eligible = sorted((sample for sample in samples if sample.tier == "near_straight"),
                      key=lambda sample: (-sample.min_paint, sample.source))
    for sample in eligible:
        if sample.clip in selected:
            continue
        image = sample.read_image()
        observed = observe(image)
        support = [np.count_nonzero(np.abs(lane.x - truth[lane.rows]) <= 5)
                   for lane, truth in zip(observed.points, sample.truth)]
        if min(support) < MIN_VISIBLE_POINTS:
            continue
        if score(sample, "B0", b0(observed))["acc5"] < BASE_B0_ACC:
            continue
        selected[sample.clip] = sample
        if len(selected) == BASE_CLIPS:
            break
    return list(selected.values())


def impose_bend(image: np.ndarray, truth: np.ndarray, level: float):
    slope = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    signed = -level if slope < 0 else level
    columns, rows = np.meshgrid(np.arange(SIZE[0], dtype=np.float32),
                                np.arange(SIZE[1], dtype=np.float32))
    image_y = np.clip(rows[:, 0], WIDE_ROWS[0], ROWS[-1])
    image_t = 2 * (image_y - ROWS[0]) / (ROWS[-1] - ROWS[0]) - 1
    shift = signed * (image_t**2 - 1)
    mapped = (columns - shift[:, None]).astype(np.float32)
    warped = cv2.remap(image, mapped, rows, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return warped, truth + signed * (T**2 - 1)


def measure(sample, image, truth, selector, p_config: PConfig, ha_config: HyperbolaConfig,
            *, level=None) -> list[dict]:
    observed = observe(image)
    p = proposed(observed, p_config).x
    ha = hyperbola_ransac(image, cfg=ha_config)
    b1_curve = b1(observed)
    chosen, _, _, sagitta = select(observed, image, p=p, ha=ha, b1_curve=b1_curve,
                                   config=selector)
    estimates = {"B0": b0(observed), "B1": b1_curve, "P_raw": p,
                 "HA_hyperbola": ha, "Linh": chosen}
    rows = []
    for method, curve in estimates.items():
        details = {"b1_sagitta_px": sagitta,
                   "p_at_bend_limit": bool(abs(np.polynomial.polynomial.polyfit(
                       T, curve.mean(axis=0), 2)[2]) >= p_config.bend_limit - 0.5)}
        if level is not None:
            details["added_sagitta_px"] = level
        rows.append(score(sample, method, curve, truth=truth, **details))
    return rows


def summarize(frame: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    return frame.groupby(groups, observed=True).agg(
        images=("source", "size"), clips=("clip", "nunique"),
        sagitta_mean=("sagitta_px", "mean"),
        acc5=("acc5", "mean"), endpoint_cap50=("endpoint_cap50", "mean"),
        far_endpoint_cap50=("far_endpoint_cap50", "mean"),
        mae_cap50=("mae_cap50", "mean"),
        b1_sagitta_px=("b1_sagitta_px", "mean"),
        p_at_bend_limit=("p_at_bend_limit", "mean"),
    ).reset_index()


def first_breakpoint(summary: pd.DataFrame, method: str):
    values = summary[summary.method == method].sort_values("added_sagitta_px")
    levels = list(values.added_sagitta_px)
    below = list(values.acc5 < ACC_FLOOR)
    return next((int(levels[i]) for i in range(len(levels) - 1)
                 if below[i] and below[i + 1]), None)


def first_endpoint_break(summary: pd.DataFrame, method: str, threshold: float = 10.0):
    values = summary[summary.method == method].sort_values("added_sagitta_px")
    levels = list(values.added_sagitta_px)
    above = list(values.far_endpoint_cap50 > threshold)
    return next((int(levels[i]) for i in range(len(levels) - 1)
                 if above[i] and above[i + 1]), None)


def plot_sweep(real: pd.DataFrame, controlled: pd.DataFrame, output_dir) -> None:
    figure, (axis_real, axis_control) = plt.subplots(1, 2, figsize=(12.4, 4.4), layout="constrained")
    for method in ("B0", "B1", "P_raw", "HA_hyperbola", "Linh"):
        if method not in set(controlled.method):
            continue
        color = PALETTE.get(method, "#ffffff")
        real_method = real[real.method == method].sort_values("sagitta_mean")
        supported = real_method[real_method.clips >= MIN_REAL_CLIPS]
        sparse = real_method[real_method.clips < MIN_REAL_CLIPS]
        axis_real.plot(supported.sagitta_mean, supported.acc5 * 100, marker="o", color=color,
                       label=method)
        axis_real.scatter(sparse.sagitta_mean, sparse.acc5 * 100, marker="x", color=color)
        control_method = controlled[controlled.method == method].sort_values("added_sagitta_px")
        axis_control.plot(control_method.added_sagitta_px, control_method.acc5 * 100,
                          marker="o", color=color, label=method)
    axis_real.set(xlabel="Annotation sagitta bin mean (px)",
                  title="Real EVAL | × = fewer than 10 clips")
    axis_control.set(xlabel="Added centreline sagitta (px)", title="Controlled EVAL | same 20 frames")
    for axis in (axis_real, axis_control):
        axis.axhline(ACC_FLOOR * 100, color="#777777", linestyle="--", linewidth=1)
        axis.set(ylabel="Acc@5 (%)", ylim=(0, 100))
        axis.legend(frameon=False, fontsize=8)
    save_plot(figure, output_dir / "curvature_sweep.png")


def plot_example(sample, selector, p_config, ha_config, breakpoint, output_dir) -> None:
    image = sample.read_image()
    levels = (0, breakpoint or 8, 40)
    figure, axes = plt.subplots(2, 3, figsize=(14.5, 5.2), layout="constrained")
    for column, level in enumerate(levels):
        warped, truth = impose_bend(image, sample.truth, level)
        observed = observe(warped)
        p = proposed(observed, p_config).x
        ha = hyperbola_ransac(warped, cfg=ha_config)
        chosen = select(observed, warped, p=p, ha=ha, b1_curve=b1(observed), config=selector)[0]
        for row, (method, curve) in enumerate((("B0", b0(observed)), ("Linh", chosen))):
            measured = score(sample, method, curve, truth=truth)
            draw_frame(axes[row, column], warped,
                       f"+{level} px | {method} | Acc@5 {measured['acc5']:.0%} | "
                       f"endpoint {measured['endpoint_cap50']:.0f} px")
            draw_lanes(axes[row, column], truth, PALETTE["truth"], linestyle="--", width=1.3)
            draw_lanes(axes[row, column], curve, PALETTE.get(method, "#ffffff"), width=1.5)
    figure.suptitle("E4 controlled bend | dashed white = warped annotation")
    save_plot(figure, output_dir / "controlled_example.png")


if __name__ == "__main__":
    main()
