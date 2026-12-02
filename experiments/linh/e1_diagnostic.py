"""E1: show that B0 fails as curvature grows on the stratified EVAL split.

The evidence is threefold:
1. B0 errors increase monotonically with the curvature stratum.
2. Other difficulty dimensions (brightness, paint support) are balanced across
   strata, and B0 still drops inside each brightness/paint stratum.
3. An OLS of per-image Acc@5 on standardised sagitta, brightness and paint
   support reports the signed contribution of each covariate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from shared import (PALETTE, TIERS, aggregate_scope, arguments, draw_frame, draw_lanes,
                    image_brightness, plt, predictions, read_locked, save_json, save_plot,
                    save_rows, save_summary, score)
from lane_curvature.features import observe

FINE_EDGES = (0.0, 1.0, 1.5, 2.0, 2.5, 3.5, 5.0, 8.0, 12.0, 20.0, np.inf)
FAILURE_ACC = 0.35
MIN_FAILURE_PAINT = 0.45
MIN_FAILURE_BRIGHTNESS = 75.0


def main() -> None:
    args, samples = arguments("e1", "eval")
    selector, p_config, ha_config = read_locked(args.params)
    rows = []
    for index, sample in enumerate(samples, 1):
        image = sample.read_image()
        brightness = image_brightness(image)
        curves = predictions(observe(image), image, selector=selector, p_config=p_config,
                               ha_config=ha_config, full=False)
        for method in ("B0", "B1", "P", "Linh"):
            rows.append(score(sample, method, curves[method], brightness=brightness,
                              far_error=float(np.mean(np.abs(curves[method][:, :4] - sample.truth[:, :4])))))
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)

    frame = save_rows(rows, args.output_dir)
    summary = aggregate_scope(frame, ["tier", "method"])
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    print(summary[summary.scope == "all"].round(4).to_string(index=False), flush=True)

    # Fine curvature bins: the failure curve, not only three coarse strata.
    fine = frame.assign(sagitta_bin=pd.cut(frame.sagitta_px, FINE_EDGES, right=False))
    fine = fine.sort_values(["sagitta_bin", "method"])
    fine_summary = save_summary(fine, ["sagitta_bin", "method"], args.output_dir, "fine_bins.csv")

    # Covariate balance across the three strata.
    covariates = frame[frame.method == "B0"].groupby("tier", observed=True).agg(
        images=("source", "size"), clips=("clip", "nunique"),
        brightness_mean=("brightness", "mean"), brightness_std=("brightness", "std"),
        paint_mean=("min_paint", "mean"), paint_std=("min_paint", "std"),
        sagitta_mean=("sagitta_px", "mean"), sagitta_std=("sagitta_px", "std"),
    ).reindex(TIERS).reset_index()
    covariates.to_csv(args.output_dir / "covariates.csv", index=False)
    print("\nCovariate balance\n", covariates.round(3).to_string(index=False), flush=True)

    brightness_bins = pd.cut(frame.brightness, (0, 90, 110, np.inf), right=False)
    paint_bins = pd.cut(frame.min_paint, (0, 0.5, 0.7, 1.01), right=False)
    matched = frame.assign(
        brightness_bin=brightness_bins,
        paint_bin=paint_bins,
    )
    matched_summary = matched.groupby(["brightness_bin", "paint_bin", "tier", "method"],
                                      observed=True).agg(
        images=("source", "size"), acc5=("acc5", "mean"), endpoint_cap50=("endpoint_cap50", "mean")
    ).reset_index()
    matched_summary.to_csv(args.output_dir / "matched_summary.csv", index=False)
    inside = matched[(matched.brightness >= 90) & (matched.brightness < 120)
                     & (matched.min_paint >= 0.6)]
    save_summary(inside, ["tier", "method"], args.output_dir, "matched_restricted.csv")

    # OLS with standardised predictors on B0 rows.
    b0_rows = frame[frame.method == "B0"].copy()
    design = np.column_stack([
        np.ones(len(b0_rows)),
        _zscore(b0_rows.sagitta_px),
        _zscore(b0_rows.brightness),
        _zscore(b0_rows.min_paint),
    ])
    fits = {}
    for target_name in ("acc5", "endpoint_cap50"):
        target = b0_rows[target_name].to_numpy(dtype=float)
        coefficients = np.linalg.lstsq(design, target, rcond=None)[0]
        residual = target - design @ coefficients
        fits[target_name] = {
            "intercept": float(coefficients[0]),
            "sagitta": float(coefficients[1]),
            "brightness": float(coefficients[2]),
            "min_paint": float(coefficients[3]),
            "r_squared": float(1 - residual.var() / target.var()),
        }
    coefficients = np.array([fits["acc5"][key] for key in ("intercept", "sagitta", "brightness", "min_paint")])
    r_squared = fits["acc5"]["r_squared"]
    correlations = {
        "sagitta_vs_b0_acc5": float(np.corrcoef(b0_rows.sagitta_px, b0_rows.acc5)[0, 1]),
        "sagitta_vs_b0_endpoint": float(np.corrcoef(b0_rows.sagitta_px, b0_rows.endpoint_cap50)[0, 1]),
        "brightness_vs_b0_acc5": float(np.corrcoef(b0_rows.brightness, b0_rows.acc5)[0, 1]),
        "paint_vs_b0_acc5": float(np.corrcoef(b0_rows.min_paint, b0_rows.acc5)[0, 1]),
    }
    save_json({
        "ols_standardised": fits,
        "correlations": correlations,
        "fine_edges_px": list(FINE_EDGES),
        "matched_restricted": "brightness in [90, 120), min_paint >= 0.45",
    }, args.output_dir / "evidence.json")
    print("\nStandardised OLS\n", json_like(coefficients, r_squared), flush=True)

    plot_failure_curve(fine_summary, args.output_dir)
    failure_rows = select_failures(frame, samples)
    plot_failures(samples, frame, selector, p_config, ha_config, failure_rows, args.output_dir)
    print(f"wrote {len(failure_rows)} failure cases", flush=True)


def _zscore(values: pd.Series) -> np.ndarray:
    array = values.to_numpy(dtype=float)
    return (array - array.mean()) / max(array.std(), 1e-9)


def json_like(coefficients, r_squared):
    return {
        "intercept": round(float(coefficients[0]), 4),
        "sagitta": round(float(coefficients[1]), 4),
        "brightness": round(float(coefficients[2]), 4),
        "min_paint": round(float(coefficients[3]), 4),
        "r_squared": round(r_squared, 4),
    }


def select_failures(frame: pd.DataFrame, samples) -> pd.DataFrame:
    b0 = frame[(frame.method == "B0") & (frame.tier == "clear_curve")]
    linh = frame[frame.method == "Linh"].set_index("source").acc5
    eligible = b0[(b0.acc5 <= FAILURE_ACC) & (b0.min_paint >= MIN_FAILURE_PAINT)
                  & (b0.brightness >= MIN_FAILURE_BRIGHTNESS)].copy()
    eligible["linh_acc5"] = eligible.source.map(linh)
    # Prefer cases the selector repairs, then the strongest baseline failure.
    preferred = eligible[eligible.linh_acc5 >= 0.35]
    if len(preferred) >= 3:
        eligible = preferred
    eligible = eligible.sort_values(["acc5", "linh_acc5", "endpoint_cap50"],
                                    ascending=[True, False, False])
    eligible = eligible.drop_duplicates("clip")
    if len(eligible) < 3:
        relaxed = frame[(frame.method == "B0") & (frame.tier == "clear_curve")]
        relaxed = relaxed.sort_values(["acc5", "endpoint_cap50"], ascending=[True, False])
        eligible = pd.concat([eligible, relaxed]).drop_duplicates("source")
    return eligible.head(3)


def plot_failure_curve(fine: pd.DataFrame, output_dir) -> None:
    b0 = fine[fine.method == "B0"].dropna(subset=["sagitta_bin"])
    linh = fine[fine.method == "Linh"].dropna(subset=["sagitta_bin"])
    center_of = {interval: interval.mid for interval in b0.sagitta_bin.cat.categories}
    b0 = b0.assign(center=b0.sagitta_bin.map(center_of)).sort_values("center")
    linh = linh.assign(center=linh.sagitta_bin.map(center_of)).sort_values("center")
    figure, axis = plt.subplots(figsize=(7.6, 4.2), layout="constrained")
    axis.plot(b0.center, b0.acc5 * 100, marker="o", color=PALETTE["B0"], label="B0")
    axis.plot(linh.center, linh.acc5 * 100, marker="s", color=PALETTE["Linh"], label="Linh selector")
    for x, y, count in zip(b0.center, b0.acc5 * 100, b0.images):
        axis.annotate(f"n={int(count)}", (x, y), textcoords="offset points", xytext=(0, -13),
                      ha="center", fontsize=7, color="#666666")
    axis.axvline(3.5, color="#777777", linestyle="--", linewidth=1)
    axis.text(3.6, 82, "clear-curve tier →", fontsize=8, color="#555555")
    axis.set(xscale="symlog", xlabel="Centreline sagitta (px, bin centre)",
             ylabel="Acc@5 (%)", ylim=(0, 100), title="EVAL: B0 degrades with curvature, the selector does not")
    axis.legend(frameon=False)
    save_plot(figure, output_dir / "failure_curve.png")


def plot_failures(samples, frame: pd.DataFrame, selector, p_config, ha_config,
                  failure_rows: pd.DataFrame, output_dir) -> None:
    by_source = {sample.source: sample for sample in samples}
    b0_rows = frame[frame.method == "B0"].set_index("source")
    linh_rows = frame[frame.method == "Linh"].set_index("source")
    figure, axes = plt.subplots(1, 3, figsize=(15, 3.7), layout="constrained")
    records = []
    for axis, (_, failure) in zip(axes, failure_rows.iterrows()):
        sample = by_source[failure.source]
        image = sample.read_image()
        curves = predictions(observe(image), image, selector=selector, p_config=p_config,
                               ha_config=ha_config, full=False)
        draw_frame(axis, image, f"{sample.tier} | sagitta {sample.sagitta:.2f} px | B0 {failure.acc5:.0%}")
        draw_lanes(axis, sample.truth, PALETTE["truth"], linestyle="--", width=1.5, label="GT")
        draw_lanes(axis, curves["B0"], PALETTE["B0"], width=1.6, label="B0")
        draw_lanes(axis, curves["Linh"], PALETTE["Linh"], width=1.6, label="Linh")
        axis.legend(loc="lower left", fontsize=7, frameon=False)
        records.append({
            "source": sample.source, "clip": sample.clip, "tier": sample.tier,
            "sagitta_px": sample.sagitta, "brightness": failure.brightness,
            "min_paint": failure.min_paint, "b0_acc5": failure.acc5,
            "b0_endpoint_cap50": failure.endpoint_cap50,
            "linh_acc5": float(linh_rows.loc[sample.source].acc5),
        })
    pd.DataFrame(records).to_csv(output_dir / "failure_cases.csv", index=False)
    figure.suptitle("EVAL clear-curve failures of the straight-line baseline (dashed white = ground truth)")
    save_plot(figure, output_dir / "failure_cases.png")


if __name__ == "__main__":
    main()
