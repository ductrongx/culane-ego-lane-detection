"""E2: sweep one important parameter of each technique on the DEV split.

Parameters cover the three stages that decide a curve:
* P's parabola ``bend_limit`` (largest curvature the quadratic can express),
* the hyperbola RANSAC ``inlier_px`` and ``min_points`` (point model support),
* the selector's curvature gate, far-end disagreement gate, hood-tail shrink
  factor and ego-lane geometry tie-break.

Values are ranked with tier-balanced Acc@5 because DEV tiers are unbalanced.
The combined selection is verified on DEV before it is locked; EVAL is never
read by this script.
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from shared import (DEFAULT_HA_CONFIG, DEFAULT_P_CONFIG, PALETTE, TIERS, TIER_LABELS, arguments,
                    balanced_acc, draw_frame, draw_lanes, image_brightness, plt, save_json,
                    save_plot, save_rows, score, summarize)
from lane_curvature.features import observe
from lane_curvature.proposed import PConfig, proposed
from ha.proposed import HyperbolaConfig, hyperbola_ransac
from linh_.method import SelectorConfig, select

# Pre-E2 production defaults, frozen so this sweep is reproducible after the
# selected values are promoted into src/linh_/method.py.
BASE_SELECTOR = SelectorConfig(curve_threshold=3.5, far_disagreement=80.0,
                               tail_alpha=0.95, tail_anchor=270.0, geometry_margin=2.0)
BASE_P_CONFIG = DEFAULT_P_CONFIG
BASE_HA_CONFIG = DEFAULT_HA_CONFIG

SWEEPS = [
    ("curve_threshold", "selector", [1.5, 2.5, 3.5, 4.5, 6.0]),
    ("far_disagreement", "selector", [40.0, 80.0, 120.0, 1e9]),
    ("tail_alpha", "selector", [0.85, 0.90, 0.95, 1.00]),
    ("geometry_margin", "selector", [0.0, 2.0, 5.0, 1e9]),
    ("bend_limit", "p", [8, 12, 16, 20, 24]),
    ("inlier_px", "hyperbola", [2.0, 3.0, 4.0, 5.0]),
    ("min_points", "hyperbola", [8, 12, 16, 20]),
]
LABEL = {"curve_threshold": "Selector: curve gate (px)",
         "far_disagreement": "Selector: far disagreement (px)",
         "tail_alpha": "Selector: hood-tail alpha",
         "geometry_margin": "Selector: geometry margin",
         "bend_limit": "P: bend limit (px)",
         "inlier_px": "Hyperbola: RANSAC inlier (px)",
         "min_points": "Hyperbola: minimum inliers"}
MARGIN = 0.0005  # require +0.05 pp balanced Acc@5 before leaving the default


def main() -> None:
    args, samples = arguments("e2", "dev")
    rows = []
    for index, sample in enumerate(samples, 1):
        image = sample.read_image()
        observed = observe(image)
        b1_curve = b1_from(observed)
        brightness = image_brightness(image)
        p_cache = {bend: proposed(observed, PConfig(bend_limit=bend)).x
                   for _, kind, values in SWEEPS if kind == "p" for bend in values}
        p_default = p_cache.get(BASE_P_CONFIG.bend_limit, proposed(observed, BASE_P_CONFIG).x)
        ha_cache = {}
        for name, kind, values in SWEEPS:
            if kind != "hyperbola":
                continue
            for value in values:
                ha_cache[(name, value)] = hyperbola_ransac(
                    image, cfg=replace(BASE_HA_CONFIG, **{name: value}))
        ha_default = ha_cache.get(("inlier_px", BASE_HA_CONFIG.inlier_px),
                                  hyperbola_ransac(image, cfg=BASE_HA_CONFIG))

        rows.append(score(sample, "Linh", select(observed, image, p=p_default, ha=ha_default,
                                                 b1_curve=b1_curve, config=BASE_SELECTOR)[0],
                          brightness=brightness, parameter="default", value="default"))

        for name, kind, values in SWEEPS:
            for value in values:
                selector = BASE_SELECTOR
                p_used, ha_used = p_default, ha_default
                if kind == "selector":
                    selector = replace(BASE_SELECTOR, **{name: value})
                elif kind == "p":
                    p_used = p_cache[value]
                elif kind == "hyperbola":
                    ha_used = ha_cache[(name, value)]
                chosen = select(observed, image, p=p_used, ha=ha_used, b1_curve=b1_curve,
                                config=selector)[0]
                rows.append(score(sample, "Linh", chosen, brightness=brightness,
                                  parameter=name, value=value))
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)

    frame = save_rows(rows, args.output_dir, "sweep_per_image.csv")
    summary = summarize(frame, ["parameter", "value", "tier"])
    summary.to_csv(args.output_dir / "sweep_summary.csv", index=False)
    ranking = rank(frame)
    ranking.to_csv(args.output_dir / "ranking.csv", index=False)
    print(ranking.to_string(index=False), flush=True)

    selection = choose(ranking)
    combined = evaluate_config(samples, selection)
    default_summary = ranking[ranking.parameter == "default"].iloc[0]
    log = selection_log(ranking, selection, default_summary, combined)
    log.to_csv(args.output_dir / "selection_log.csv", index=False)
    print(log.round(4).to_string(index=False), flush=True)

    if combined["balanced_acc5"] + 1e-6 >= default_summary.balanced_acc5:
        locked = selection
        status = "combined DEV selection beats or ties the default"
    else:
        locked = default_selection()
        status = "combined selection did not beat the default; defaults locked"
    payload = {
        "split": "dev",
        "source": "experiments/linh/e2_parameters.py",
        "protocol": "tier-balanced Acc@5, margin +0.05 pp; EVAL untouched",
        "margin_pp": MARGIN * 100,
        "status": status,
        "dev_balanced_acc5": combined["balanced_acc5"] if locked is selection else default_summary.balanced_acc5,
        "selector": {
            "curve_threshold": locked["curve_threshold"],
            "far_disagreement": locked["far_disagreement"],
            "tail_alpha": locked["tail_alpha"],
            "tail_anchor": BASE_SELECTOR.tail_anchor,
            "geometry_margin": locked["geometry_margin"],
            "use_tail": True,
            "use_far": True,
            "use_geometry": True,
            "force": None,
        },
        "p": {"bend_limit": int(locked["bend_limit"])},
        "hyperbola": {"inlier_px": locked["inlier_px"], "min_points": locked["min_points"]},
        "dev_tiers": {tier: int((frame[frame.parameter == "default"].tier == tier).sum()) for tier in TIERS},
    }
    save_json(payload, args.output_dir / "selected_params.json")
    plot_ranking(ranking, args.output_dir)
    plot_pipeline(samples, locked, args.output_dir)
    plot_sweep_examples(samples, locked, args.output_dir)
    print("locked:", payload["selector"], payload["p"], payload["hyperbola"], flush=True)


def b1_from(observed):
    from lane_curvature.baselines import b1
    return b1(observed)


def rank(frame: pd.DataFrame) -> pd.DataFrame:
    records = []
    default = frame[frame.parameter == "default"]
    records.append({"parameter": "default", "value": "default",
                    "balanced_acc5": balanced_acc(default, "Linh"),
                    "overall_acc5": float(default.acc5.mean()), "images": int(len(default))})
    for name, _, values in SWEEPS:
        for value in values:
            subset = frame[(frame.parameter == name) & (frame.value.astype(str) == str(value))]
            records.append({"parameter": name, "value": value,
                            "balanced_acc5": balanced_acc(subset, "Linh"),
                            "overall_acc5": float(subset.acc5.mean()), "images": int(len(subset))})
    result = pd.DataFrame(records)
    default_balanced = result.loc[result.parameter == "default", "balanced_acc5"].iloc[0]
    result["delta_vs_default_pp"] = (result.balanced_acc5 - default_balanced) * 100
    return result


def choose(ranking: pd.DataFrame) -> dict:
    defaults = {"curve_threshold": BASE_SELECTOR.curve_threshold,
                "far_disagreement": BASE_SELECTOR.far_disagreement,
                "tail_alpha": BASE_SELECTOR.tail_alpha,
                "geometry_margin": BASE_SELECTOR.geometry_margin,
                "bend_limit": BASE_P_CONFIG.bend_limit,
                "inlier_px": BASE_HA_CONFIG.inlier_px,
                "min_points": BASE_HA_CONFIG.min_points}
    chosen = dict(defaults)
    base = ranking[ranking.parameter == "default"].balanced_acc5.iloc[0]
    for name, _, values in SWEEPS:
        subset = ranking[ranking.parameter == name]
        best = subset.loc[subset.balanced_acc5.idxmax()]
        if best.balanced_acc5 >= base + MARGIN:
            chosen[name] = best.value
    return chosen


def default_selection() -> dict:
    return {"curve_threshold": BASE_SELECTOR.curve_threshold,
            "far_disagreement": BASE_SELECTOR.far_disagreement,
            "tail_alpha": BASE_SELECTOR.tail_alpha,
            "geometry_margin": BASE_SELECTOR.geometry_margin,
            "bend_limit": BASE_P_CONFIG.bend_limit,
            "inlier_px": BASE_HA_CONFIG.inlier_px,
            "min_points": BASE_HA_CONFIG.min_points}


def make_configs(selection: dict) -> tuple[SelectorConfig, PConfig, HyperbolaConfig]:
    selector = SelectorConfig(
        curve_threshold=float(selection["curve_threshold"]),
        far_disagreement=float(selection["far_disagreement"]),
        tail_alpha=float(selection["tail_alpha"]),
        geometry_margin=float(selection["geometry_margin"]),
    )
    p_config = PConfig(bend_limit=int(selection["bend_limit"]))
    ha_config = HyperbolaConfig(inlier_px=float(selection["inlier_px"]),
                                min_points=int(selection["min_points"]))
    return selector, p_config, ha_config


def evaluate_config(samples, selection: dict) -> dict:
    selector, p_config, ha_config = make_configs(selection)
    rows = []
    for sample in samples:
        image = sample.read_image()
        observed = observe(image)
        p = proposed(observed, p_config).x
        ha = hyperbola_ransac(image, cfg=ha_config)
        chosen = select(observed, image, p=p, ha=ha, b1_curve=b1_from(observed),
                        config=selector)[0]
        rows.append(score(sample, "Linh", chosen))
    frame = pd.DataFrame(rows)
    return {"balanced_acc5": balanced_acc(frame, "Linh"), "overall_acc5": float(frame.acc5.mean())}


def selection_log(ranking, selection, default_summary, combined) -> pd.DataFrame:
    records = []
    for name, _, _ in SWEEPS:
        default_value = default_selection()[name]
        default_row = ranking[(ranking.parameter == name)
                              & (ranking.value.astype(str) == str(default_value))].iloc[0]
        chosen_value = selection[name]
        chosen_row = ranking[(ranking.parameter == name)
                             & (ranking.value.astype(str) == str(chosen_value))].iloc[0]
        records.append({"parameter": name, "default": default_value, "chosen": chosen_value,
                        "default_balanced_acc5": default_row.balanced_acc5,
                        "chosen_balanced_acc5": chosen_row.balanced_acc5,
                        "delta_pp": (chosen_row.balanced_acc5 - default_row.balanced_acc5) * 100})
    records.append({"parameter": "combined", "default": "default", "chosen": "combined",
                    "default_balanced_acc5": default_summary.balanced_acc5,
                    "chosen_balanced_acc5": combined["balanced_acc5"],
                    "delta_pp": (combined["balanced_acc5"] - default_summary.balanced_acc5) * 100})
    return pd.DataFrame(records)


def plot_ranking(ranking: pd.DataFrame, output_dir) -> None:
    figure, axes = plt.subplots(2, 4, figsize=(15, 6.4), layout="constrained")
    default = ranking[ranking.parameter == "default"].balanced_acc5.iloc[0] * 100
    for axis, (name, _, values) in zip(axes.flat, SWEEPS):
        subset = ranking[ranking.parameter == name].copy()
        subset["x"] = [str(value) for value in subset.value]
        axis.plot(subset.x, subset.balanced_acc5 * 100, marker="o", color="#3ee5ff")
        axis.axhline(default, color="#888888", linestyle="--", linewidth=1, label="default")
        axis.set(title=LABEL[name], ylabel="Balanced Acc@5 (%)", ylim=(40, 80))
        axis.tick_params(axis="x", labelsize=7, rotation=20)
        axis.legend(frameon=False, fontsize=7)
    axes.flat[-1].axis("off")
    figure.suptitle("E2: one-at-a-time DEV parameter sweep (tier-balanced Acc@5)")
    save_plot(figure, output_dir / "parameter_ranking.png")


def plot_pipeline(samples, selection: dict, output_dir) -> None:
    selector, p_config, ha_config = make_configs(selection)
    sample = max((s for s in samples if s.tier == "clear_curve"),
                 key=lambda s: s.min_paint)
    image = sample.read_image()
    observed = observe(image)
    p = proposed(observed, p_config).x
    ha, steps = hyperbola_ransac(image, cfg=ha_config, return_steps=True)
    chosen, _, _, sagitta = select(observed, image, p=p, ha=ha, b1_curve=b1_from(observed),
                                   config=selector)
    figure, axes = plt.subplots(1, 5, figsize=(18, 3.4), layout="constrained")
    draw_frame(axes[0], image, "1. Input + ground truth")
    draw_lanes(axes[0], sample.truth, PALETTE["truth"], linestyle="--", width=1.5)
    ridge = observed.ridge
    axes[1].imshow(ridge, cmap="magma", extent=(0, 640, 360, 0), aspect="auto")
    axes[1].set(xlim=(0, 639), ylim=(330, 187), title="2. Ridge evidence (step scale)")
    axes[1].tick_params(labelsize=7)
    draw_frame(axes[2], image, f"3. P candidate | sagitta {sagitta:.2f} px")
    draw_lanes(axes[2], sample.truth, PALETTE["truth"], linestyle="--", width=1.2)
    draw_lanes(axes[2], p, PALETTE["P"])
    draw_frame(axes[3], image, f"4. Hyperbola RANSAC | {steps['used']}")
    draw_lanes(axes[3], sample.truth, PALETTE["truth"], linestyle="--", width=1.2)
    draw_lanes(axes[3], ha, PALETTE["HA_hyperbola"])
    draw_frame(axes[4], image, "5. Selector output")
    draw_lanes(axes[4], sample.truth, PALETTE["truth"], linestyle="--", width=1.2)
    draw_lanes(axes[4], chosen, PALETTE["Linh"])
    figure.suptitle(f"Pipeline stages on {sample.source}")
    save_plot(figure, output_dir / "pipeline_steps.png")


def plot_sweep_examples(samples, selection: dict, output_dir) -> None:
    selector, p_config, ha_config = make_configs(selection)
    picks = []
    for tier in TIERS:
        picks.append(max((s for s in samples if s.tier == tier), key=lambda s: s.min_paint))
    for name, kind, values in SWEEPS:
        if name not in ("curve_threshold", "bend_limit", "inlier_px"):
            continue
        figure, axes = plt.subplots(len(values), len(picks), figsize=(13.5, 2.5 * len(values)),
                                    layout="constrained", squeeze=False)
        for row, value in enumerate(values):
            selector_v, p_v, ha_v = selector, p_config, ha_config
            if kind == "selector":
                selector_v = replace(selector, **{name: value})
            elif kind == "p":
                p_v = replace(p_config, bend_limit=int(value))
            else:
                ha_v = replace(ha_config, inlier_px=float(value))
            for column, sample in enumerate(picks):
                image = sample.read_image()
                observed = observe(image)
                p = proposed(observed, p_v).x
                ha = hyperbola_ransac(image, cfg=ha_v)
                chosen = select(observed, image, p=p, ha=ha, b1_curve=b1_from(observed),
                                config=selector_v)[0]
                measured = score(sample, "Linh", chosen)
                draw_frame(axes[row, column], image,
                           f"{LABEL[name]} = {value:g} | {TIER_LABELS.get(sample.tier, sample.tier)} | "
                           f"Acc@5 {measured['acc5']:.0%}")
                draw_lanes(axes[row, column], sample.truth, PALETTE["truth"],
                           linestyle="--", width=1.2)
                draw_lanes(axes[row, column], chosen, PALETTE["Linh"], width=1.4)
        figure.suptitle(f"E2 visual sweep: {LABEL[name]} (rows) on DEV tiers (columns)")
        save_plot(figure, output_dir / f"sweep_examples_{name}.png")


if __name__ == "__main__":
    main()
