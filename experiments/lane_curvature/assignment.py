"""Run the four lane-curvature experiments specified in the course assignment."""

import argparse
from dataclasses import replace
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from assignment_controls import (ACC_FLOOR, FAILURE_ACC, LEVELS, MIN_VISIBLE_POINTS, first_breakpoint, impose_bend,
                                 measure_input, select_base_frames)
from shared import (COLORS, ROOT, draw_comparison, draw_frame, draw_lanes,
                    observe_sample, plt, read_config, save_plot, score, summarize)
from assignment_sweep import run_e2
from lane_curvature import PConfig, b0, proposed
from lane_curvature.data import DEFAULT_MANIFEST, TIERS, load_samples
from lane_curvature.baselines import fit_reference
from lane_curvature.features import ROWS, SIZE, T


DEFAULT_OUTPUT = ROOT / "result"
CONTROL_LEVEL = 16
TOLERANCE = 5


def write_csv(records, path):
    frame = pd.DataFrame(records)
    frame.to_csv(path, index=False)
    return frame


def write_json(payload, path):
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def match_triplets(samples, diagnostics, manifest):
    metadata = pd.read_csv(manifest).set_index("source_image")
    supported = {sample.source: sample for sample in samples
                 if diagnostics.loc[sample.source, "min_support_rows"] >= 6
                 and diagnostics.loc[sample.source, "min_support_bands"] >= 2}
    pools = {tier: sorted((s for s in supported.values() if s.tier == tier), key=lambda s: s.source)
             for tier in TIERS}
    matches, used = [], set()
    for clear in pools[TIERS[2]]:
        driver = clear.source.split("/")[0]
        light = metadata.loc[clear.source, "median_road_luma"]
        pair = []
        for tier in TIERS[:2]:
            candidates = []
            for sample in pools[tier]:
                if sample.source in used or sample.source.split("/")[0] != driver:
                    continue
                delta_light = abs(metadata.loc[sample.source, "median_road_luma"] - light)
                delta_paint = abs(sample.min_paint - clear.min_paint)
                if delta_light <= 20 and delta_paint <= .20:
                    candidates.append((delta_light / 20 + delta_paint / .20, sample.source, sample))
            if not candidates:
                break
            pair.append(min(candidates)[2])
        if len(pair) == 2:
            used.update(s.source for s in pair)
            matches.extend(dict(group=clear.source, source=s.source, tier=s.tier,
                                road_luma=metadata.loc[s.source, "median_road_luma"], min_paint=s.min_paint)
                           for s in (*pair, clear))
    return pd.DataFrame(matches, columns=["group", "source", "tier", "road_luma", "min_paint"])


def real_evaluation(samples, manifest, config, e1, e3):
    e1_records, e3_records, diagnostics, curves = [], [], [], {}
    no_far = replace(config, far_join=0)
    straight = replace(no_far, bend_limit=0, curve_limit=0)
    for index, sample in enumerate(samples, 1):
        observed = observe_sample(sample)
        baseline = b0(observed)
        prediction = proposed(observed, config).x
        common = [score(sample, "B0", baseline), score(sample, "P", prediction)]
        line = fit_reference(sample.truth, 1)
        quadratic = fit_reference(sample.truth, 2)
        e1_records.extend(common + [score(sample, "line_on_labels", line),
                                    score(sample, "quadratic_on_labels", quadratic)])
        reference = proposed(observed, no_far).x if config.far_join else prediction
        e3_records.extend(common + [score(sample, "P_no_far", reference),
                                    score(sample, "P_straight_no_far", proposed(observed, straight).x)])
        diagnostics.append(measure_input(sample, observed))
        if sample.tier == TIERS[2]:
            curves[sample.source] = sample, baseline, prediction, line, quadratic
        if index % 50 == 0:
            print(f"E1 / E3 EVAL {index}/{len(samples)}", flush=True)
    real = write_csv(e1_records, e1 / "per_image.csv")
    summarize(real, ["tier", "method"]).to_csv(e1 / "summary.csv", index=False)
    evidence = write_csv(diagnostics, e1 / "input_diagnostics.csv").set_index("source")
    matches = match_triplets(samples, evidence, manifest)
    matches.to_csv(e1 / "matched_sources.csv", index=False)
    summarize(real[real.source.isin(matches.source)], ["tier", "method"]).to_csv(e1 / "matched_summary.csv", index=False)
    real_gallery(real, curves, evidence, e1)
    ablation = write_csv(e3_records, e3 / "per_image.csv")
    summary = summarize(ablation, ["tier", "method"])
    summary.to_csv(e3 / "summary.csv", index=False)
    table = (summary.pivot(index="tier", columns="method", values="acc5") * 100).reindex(TIERS)
    table.subtract(table["P_no_far"], axis=0).to_csv(e3 / "delta_from_p_no_far_pp.csv")
    plot_ablation(table, e3 / "ablation.png")


def plot_ablation(table, path):
    figure, axis = plt.subplots(figsize=(9.4, 4.3), layout="constrained")
    table[["B0", "P", "P_no_far", "P_straight_no_far"]].plot.bar(ax=axis, rot=0)
    axis.set(ylabel="Acc@5 (%)", ylim=(0, 100), xlabel="Real EVAL tier",
             title="E3 | Curve ablation compares the two variants with far correction off")
    axis.legend(frameon=False)
    save_plot(figure, path)


def real_gallery(real, curves, evidence, output):
    points = real[real.tier == TIERS[2]].pivot(index="source", columns="method", values="acc5")
    endpoints = real[(real.tier == TIERS[2]) & (real.method == "line_on_labels")].set_index("source").endpoint_cap50
    candidates = points.join(endpoints.rename("line_label_endpoint_px")).join(evidence.min_candidate_inliers)
    candidates = candidates[(candidates.B0 < FAILURE_ACC) & (candidates.line_label_endpoint_px > TOLERANCE)
                            & (candidates.quadratic_on_labels > candidates.line_on_labels)]
    candidates = candidates.sort_values(["min_candidate_inliers", "B0"], ascending=[False, True])
    chosen, clips = [], set()
    for source in candidates.index:
        sample = curves[source][0]
        if sample.clip not in clips:
            chosen.append(source)
            clips.add(sample.clip)
        if len(chosen) == 3:
            break
    candidates.loc[chosen].to_csv(output / "real_failure_examples.csv")
    if len(chosen) < 3:
        print(f"E1 real images meeting the three failure conditions: {len(chosen)}", flush=True)
    if not chosen:
        return
    figure, axes = plt.subplots(len(chosen), 5, figsize=(16.0, 2.3 * len(chosen)),
                               squeeze=False, layout="constrained")
    for panels, source in zip(axes, chosen):
        sample, baseline, prediction, line, quadratic = curves[source]
        image = sample.read_image()
        observed = observe_sample(sample, image)
        draw_frame(panels[0], image, f"Real frame {sample.image.stem} | C={sample.sagitta:.1f} px\nB0 image candidates")
        draw_lanes(panels[0], sample.truth, COLORS["truth"], linestyle="--")
        for lane in observed.points:
            panels[0].scatter(lane.x, ROWS[lane.rows], color="#ffe477", s=9)
        values = candidates.loc[source]
        views = ((baseline, "B0", "B0", values.B0), (prediction, "P", "P", values.P),
                 (line, "B0", "Line on labels", values.line_on_labels),
                 (quadratic, "B1", "Quadratic on labels", values.quadratic_on_labels))
        for axis, (estimate, color, label, acc) in zip(panels[1:], views):
            draw_comparison(axis, image, sample.truth, estimate, color, f"{label} | {acc:.1%}")
    figure.suptitle("E1 | Real EVAL failures | Cyan dashes: labels | Yellow dots: B0 candidates")
    save_plot(figure, output / "real_failure_examples.png")


def valid_control(sample):
    sign = -1 if np.polynomial.polynomial.polyfit(T, sample.truth.mean(axis=0), 2)[2] < 0 else 1
    label = sample.truth + sign * max(LEVELS) * (T**2 - 1)
    return label.min() >= 0 and label.max() < SIZE[0]


def ideal_pair(truth, cap):
    bend = np.polynomial.polynomial.polyfit(T, truth.mean(axis=0), 2)[2]
    component = np.clip(bend, -cap, cap) * (T**2 - 1)
    line = np.polynomial.polynomial.polyfit(T, (truth - component).T, 1)
    return np.polynomial.polynomial.polyval(T, line) + component


def theoretical_prediction(levels, cap):
    shape = T**2 - np.mean(T**2)
    scores = [{"method": "ideal_model", "added_sagitta_px": level,
               "acc5": float(np.mean(np.abs(max(0., level - cap) * shape) <= TOLERANCE))}
              for level in levels]
    return dict(cap_px=cap, endpoint_gt_5_px=cap + TOLERANCE / (1 - np.mean(T**2)),
                ideal_acc5_break_px=first_breakpoint(pd.DataFrame(scores), "ideal_model"), ideal_curve=scores)


def controlled_evaluation(samples, config, e1, e4):
    sources = select_base_frames([s for s in samples if valid_control(s)])
    if not sources:
        raise ValueError("No suitable near-straight EVAL clips for the paired curvature intervention.")
    records, illustrations = [], {}
    cap = max(config.bend_limit, config.curve_limit)
    for sample in sources:
        image = sample.read_image()
        pair = {}
        for level in LEVELS:
            warped, truth = impose_bend(image, sample.truth, level)
            observed = observe_sample(sample, warped)
            baseline = b0(observed)
            prediction = proposed(observed, config).x
            values = [(name, estimate) for name, estimate in (("B0", baseline), ("P", prediction),
                                                             ("ideal_on_labels", ideal_pair(truth, cap)))]
            metrics = [score(sample, name, estimate, truth=truth, added_sagitta_px=level)
                       for name, estimate in values]
            records.extend(metrics)
            if level in (0, CONTROL_LEVEL):
                pair[level] = (warped, truth, baseline, prediction, metrics)
        illustrations[sample.source] = pair
        print(f"E4 paired clips {len(illustrations)}/{len(sources)}", flush=True)
    frame = write_csv(records, e4 / "per_image.csv")
    averages = summarize(frame, ["added_sagitta_px", "method"])
    averages.to_csv(e4 / "summary.csv", index=False)
    paired = frame[(frame.method.isin(("B0", "P"))) & frame.added_sagitta_px.isin((0, CONTROL_LEVEL))]
    paired.to_csv(e1 / "controlled_pairs.csv", index=False)
    summarize(paired, ["added_sagitta_px", "method"]).to_csv(e1 / "controlled_summary.csv", index=False)
    paired_gallery(sources, illustrations, e1)
    breaks = {method: first_breakpoint(averages, method) for method in ("B0", "P", "ideal_on_labels")}
    ideal_end = averages[averages.method == "ideal_on_labels"].sort_values("added_sagitta_px")
    first = ideal_end.loc[ideal_end.endpoint_cap50 > TOLERANCE, "added_sagitta_px"]
    summary = dict(clips=len(sources), floor=ACC_FLOOR, consecutive_levels=2,
                   min_points_per_boundary=MIN_VISIBLE_POINTS, breaks_px=breaks,
                   label_fit_first_mean_endpoint_gt_5_px=int(first.iloc[0]) if not first.empty else None,
                   prediction=theoretical_prediction(LEVELS, cap))
    write_json(summary, e4 / "breakpoint.json")
    figure, axes = plt.subplots(1, 2, figsize=(12.2, 4.4), layout="constrained")
    for method, group in averages.groupby("method"):
        group = group.sort_values("added_sagitta_px")
        axes[0].plot(group.added_sagitta_px, group.acc5 * 100, marker="o", label=method)
        axes[1].plot(group.added_sagitta_px, group.endpoint_cap50, marker="o", label=method)
    axes[0].axhline(ACC_FLOOR * 100, color="#555", linestyle="--", linewidth=1)
    axes[1].axhline(TOLERANCE, color="#555", linestyle="--", linewidth=1)
    axes[1].axvline(summary["prediction"]["endpoint_gt_5_px"], color="#555", linestyle=":", linewidth=1)
    axes[0].set(ylabel="Acc@5 (%)", ylim=(0, 102))
    axes[1].set(ylabel="Mean maximum endpoint error (px)")
    for axis in axes:
        axis.set(xlabel="Added sagitta (px)", title=f"Same {len(sources)} EVAL clips at every level")
        axis.legend(frameon=False)
    save_plot(figure, e4 / "curvature_sweep.png")


def paired_gallery(samples, illustrations, output):
    failures = [s for s in samples if illustrations[s.source][0][-1][0]["acc5"] >= FAILURE_ACC
                and illustrations[s.source][CONTROL_LEVEL][-1][0]["acc5"] < FAILURE_ACC]
    selected = failures[:3]
    write_csv([dict(source=sample.source, B0_at_0=illustrations[sample.source][0][-1][0]["acc5"],
                    B0_at_control=illustrations[sample.source][CONTROL_LEVEL][-1][0]["acc5"])
               for sample in selected], output / "controlled_failure_examples.csv")
    if not selected:
        return
    figure, axes = plt.subplots(len(selected), 4, figsize=(13.6, 2.3 * len(selected)),
                               squeeze=False, layout="constrained")
    for panels, sample in zip(axes, selected):
        pair = illustrations[sample.source]
        for positions, level in ((panels[:2], 0), (panels[2:], CONTROL_LEVEL)):
            image, truth, baseline, prediction, metrics = pair[level]
            for axis, method, estimate, metric in zip(positions, ("B0", "P"), (baseline, prediction), metrics):
                draw_comparison(axis, image, truth, estimate, method,
                                f"{sample.image.stem} | +{level} px | {method} {metric['acc5']:.1%}")
    figure.suptitle("E1 | Paired comparison on real source images | Only the imposed horizontal warp varies")
    save_plot(figure, output / "controlled_failure_examples.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--phase", choices=("all", "dev", "eval"), default="all")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    paths = {part: args.output_dir / part for part in ("e1", "e2", "e3", "e4")}
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    lock = paths["e2"] / "selected_params.json"
    if args.phase in ("all", "dev"):
        seed = replace(PConfig(), far_join=240, far_margin=.2)
        run_e2(load_samples(args.manifest, "dev"), seed, paths["e2"])
    if args.phase in ("all", "eval"):
        config = read_config(lock)
        prediction = theoretical_prediction(LEVELS, max(config.bend_limit, config.curve_limit))
        write_json(prediction, paths["e4"] / "prediction_before_eval.json")
        samples = load_samples(args.manifest, "eval")
        real_evaluation(samples, args.manifest, config, paths["e1"], paths["e3"])
        controlled_evaluation(samples, config, paths["e1"], paths["e4"])
    print(args.output_dir)


if __name__ == "__main__":
    main()
