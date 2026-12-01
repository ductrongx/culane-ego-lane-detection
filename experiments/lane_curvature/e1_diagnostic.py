"""E1: diagnose curvature failures on real, stratified EVAL frames."""

import numpy as np
import pandas as pd

from shared import (COLORS, SCREENED, TIERS, arguments, compare, draw_comparison, draw_frame,
                    draw_lanes, plt, read_config, save_plot, save_stratified, score, summarize)
from lane_curvature import observe
from lane_curvature.baselines import fit_reference
from lane_curvature.features import BLOCKS, ROWS, SEARCH_ROWS
from lane_curvature.proposed import endpoint_p, previous_p, ridge_pair


PIXEL_TOLERANCE = 5
FAILURE_ACC = .75
MIN_SUPPORT_ROWS = 6
MIN_SUPPORT_BANDS = 2


def main():
    args, samples = arguments("e1", "eval")
    config = read_config(args.params)
    rows, controls = [], []
    for sample in samples:
        observed = observe(sample.read_image())
        controls.append(measure_input(sample, observed))
        methods, chosen = compare(observed, config)
        methods["P_endpoint"] = endpoint_p(observed).x
        methods["P_previous"] = previous_p(observed).x
        if config.stripe_mix:
            methods["P_ridge"] = ridge_pair(observed, config).x
        methods.update(oracle_B0=fit_reference(sample.truth, 1), oracle_B1=fit_reference(sample.truth, 2))
        for method, prediction in methods.items():
            rows.append(score(sample, method, prediction,
                              selected_model=chosen.model if method == "P" else "",
                              pair_verified=method == "P" and chosen.pair_verified,
                              stripe_verified=method == "P" and chosen.stripe_verified,
                              direction_verified=method == "P" and chosen.direction_verified,
                              far_corrected=method == "P" and chosen.far_corrected,
                              bend_px=chosen.bend if method == "P" else np.nan))
    frame, _ = save_stratified(rows, args.output_dir)
    controls = pd.DataFrame(controls).set_index("source")
    matched = match_visibility(controls)
    controls.assign(matched=controls.index.isin(matched)).to_csv(args.output_dir / "input_diagnostics.csv")
    matched_summary = summarize(frame[frame.source.isin(matched)], ["tier", "method"])
    matched_summary.to_csv(args.output_dir / "matched_summary.csv", index=False)
    print("Visibility-matched EVAL:", matched_summary.round(4).to_string(index=False), sep="\n", flush=True)
    paired_comparison(frame, args.output_dir)
    diagnostic_gallery(samples, frame, controls, args.output_dir, config)
    revision_gallery(samples, frame, args.output_dir, config)
    geometry_plot(frame, args.output_dir)


def measure_input(sample, observed):
    # Inspect image evidence around the annotation without using predictions
    # to decide inclusion. Only inspect rows the detector can actually see.
    rows = np.flatnonzero(SEARCH_ROWS)
    centers = np.rint(sample.truth[:, rows]).astype(int)
    cols = np.clip(centers[:, :, None] + np.arange(-4, 5), 0, observed.ridge.shape[1] - 1)
    support = (observed.ridge[rows[None, :, None], cols] >= 6).any(axis=2)
    bands = np.stack([support[:, BLOCKS[rows] == band].any(axis=1)
                      for band in np.unique(BLOCKS[rows])], axis=1)
    points = [np.abs(lane.x - truth[lane.rows]) <= PIXEL_TOLERANCE
              for lane, truth in zip(observed.points, sample.truth)]
    counts = support.sum(axis=1)
    return dict(source=sample.source, clip=sample.clip, tier=sample.tier,
                source_category=sample.source_category, visibility=sample.visibility,
                left_support_rows=counts[0], right_support_rows=counts[1],
                min_support_rows=counts.min(), min_support_bands=bands.sum(axis=1).min(),
                left_inliers=points[0].sum(), right_inliers=points[1].sum(),
                min_candidate_inliers=min(side.sum() for side in points),
                min_candidate_precision=min(side.sum() / max(1, side.size) for side in points))


def match_visibility(controls):
    # One frame per clip within a tier. Retain equal counts in every stratum
    # of source category and weak-side visibility represented in all tiers.
    eligible = controls[(controls.visibility == SCREENED)
                        & (controls.min_support_rows >= MIN_SUPPORT_ROWS)
                        & (controls.min_support_bands >= MIN_SUPPORT_BANDS)]
    eligible = eligible.sort_index().drop_duplicates(["tier", "clip"])
    matched = []
    for _, stratum in eligible.groupby(["source_category", "min_support_rows"], sort=True):
        tiers = [stratum[stratum.tier == tier] for tier in TIERS]
        count = min(map(len, tiers))
        for group in tiers:
            matched.extend(group.index[:count])
    return matched


def paired_comparison(frame, output_dir):
    """Resample complete clips for paired Acc@5 differences on real images."""
    rng = np.random.default_rng(20261201)
    values = frame.pivot(index=["tier", "clip", "source"], columns="method", values="acc5")
    rows = []
    for tier, group in values.groupby(level="tier"):
        for baseline in ("B0", "B1", "P_previous", "P_endpoint", "P_ridge"):
            if baseline not in group:
                continue
            delta = group.P - group[baseline]
            clips = delta.groupby(level="clip").agg(["sum", "size"])
            weights = rng.multinomial(len(clips), np.full(len(clips), 1 / len(clips)), size=5000)
            means = weights @ clips["sum"].to_numpy() / (weights @ clips["size"].to_numpy())
            low, high = np.quantile(means, [.025, .975])
            rows.append(dict(tier=tier, baseline=baseline, images=len(delta), clips=len(clips),
                             delta_pp=100 * delta.mean(), lo95_pp=100 * low, hi95_pp=100 * high))
    pd.DataFrame(rows).to_csv(output_dir / "paired_comparison.csv", index=False)


def revision_gallery(samples, frame, output_dir, config):
    """Show one endpoint gain and one regression on real clear-curve frames."""
    previous = "P_ridge" if config.stripe_mix else "P_endpoint"
    clear = frame[(frame.tier == TIERS[2]) & (frame.method.isin(("P", previous)))]
    endpoints = clear.pivot(index="source", columns="method", values="endpoint_cap50")
    gains = endpoints[previous] - endpoints.P
    if not (gains.max() > 0 and gains.min() < 0):
        return
    by_source = {sample.source: sample for sample in samples}
    figure, axes = plt.subplots(2, 4, figsize=(15.2, 3.7), layout="constrained")
    for panels, (name, source) in zip(axes, (("Largest gain", gains.idxmax()), ("Largest regression", gains.idxmin()))):
        sample = by_source[source]
        image = sample.read_image()
        observed = observe(image)
        predictions, _ = compare(observed, config)
        predictions[previous] = (ridge_pair(observed, config).x if config.stripe_mix else endpoint_p(observed).x)
        draw_frame(panels[0], image, f"{name} | {sample.image.stem}\nReal clear curve, {sample.sagitta:.1f}px")
        for axis, method in zip(panels[1:], ("B0", previous, "P")):
            measured = score(sample, method, predictions[method])
            draw_comparison(axis, image, sample.truth, predictions[method], method,
                            f"{method} | Acc@5 {measured['acc5']:.0%}\nWorst endpoint {measured['endpoint_cap50']:.1f}px")
    figure.suptitle("E1 revision examples | dashed cyan: label | each row selected by endpoint change")
    save_plot(figure, output_dir / "revision_examples.png")


def diagnostic_gallery(samples, frame, controls, output_dir, config):
    sample_by_id = {sample.source: sample for sample in samples}
    values = frame.pivot(index="source", columns="method", values="acc5")
    oracle = frame[frame.method == "oracle_B0"].set_index("source")
    values["oracle_endpoint"] = oracle.endpoint_cap50
    values["sagitta_px"] = oracle.sagitta_px
    values = values.join(controls)
    values["geometric_signature"] = ((values.oracle_endpoint > PIXEL_TOLERANCE)
                                     & (values.oracle_B1 > values.oracle_B0))
    failures = values[(values.B0 < FAILURE_ACC) & (values.tier == "clear_curve")
                      & (values.visibility == SCREENED) & values.geometric_signature].sort_values(
        ["min_candidate_inliers", "min_candidate_precision", "oracle_endpoint", "B0"],
        ascending=[False, False, False, True])
    examples, clips = [], set()
    for source in failures.index:
        sample = sample_by_id[source]
        if sample.clip not in clips:
            examples.append(sample)
            clips.add(sample.clip)
        if len(examples) == 3:
            break
    case_paths = [output_dir / name for name in ("failure_cases.csv", "failure_cases.png")]
    if not examples:
        for path in case_paths:
            path.unlink(missing_ok=True)
        print("No clear-curve EVAL failures met the geometry criteria.", flush=True)
        return
    if len(examples) < 3:
        print(f"Found only {len(examples)} qualifying failures from different clips.", flush=True)
    values.loc[[sample.source for sample in examples]].to_csv(case_paths[0])
    figure, axes = plt.subplots(len(examples), 6, figsize=(19.5, 1.55 * len(examples)),
                               squeeze=False, layout="constrained")
    for panels, sample in zip(axes, examples):
        image = sample.read_image()
        observed = observe(image)
        methods, _ = compare(observed, config)
        row = values.loc[sample.source]
        draw_frame(panels[0], image, f"{sample.image.stem} | C={sample.sagitta:.1f} px\nImage candidates")
        draw_lanes(panels[0], sample.truth, COLORS["truth"], linestyle="--")
        for lane in observed.points:
            panels[0].scatter(lane.x, ROWS[lane.rows], color="#ffe477", s=12, zorder=4)
        panels[0].axhline(ROWS[SEARCH_ROWS][-1], color="white", linestyle=":", linewidth=.8)
        for axis, method in zip(panels[1:4], ("B0", "B1", "P")):
            draw_comparison(axis, image, sample.truth, methods[method], method,
                            f"{method} from image | {row[method]:.0%}")
        for axis, method, degree in zip(panels[4:], ("B0", "B1"), (1, 2)):
            draw_comparison(axis, image, sample.truth, fit_reference(sample.truth, degree), method,
                            f"{method} fit to label points | {row[f'oracle_{method}']:.0%}")
    figure.suptitle("E1 | Real curved-lane failures | cyan dashes: labels | yellow dots: image candidates")
    save_plot(figure, case_paths[1])


def geometry_plot(frame, output_dir):
    figure, axis = plt.subplots(figsize=(7.4, 4.5), layout="constrained")
    for method in ("B0", "B1"):
        oracle = frame[frame.method == f"oracle_{method}"]
        axis.scatter(oracle.sagitta_px, oracle.endpoint_cap50, color=COLORS[method],
                     alpha=.53, s=18, label=f"{method} fit to label points")
    axis.axhline(5, color="#bf5429", linestyle="--", label="5 px tolerance")
    axis.set(xlabel="Annotated centerline sagitta (px)", ylabel="Maximum endpoint error, capped at 50 px",
             title="Geometry diagnosis | line and quadratic on the same label points")
    axis.legend(frameon=False)
    save_plot(figure, output_dir / "oracle_geometry.png")


if __name__ == "__main__":
    main()
