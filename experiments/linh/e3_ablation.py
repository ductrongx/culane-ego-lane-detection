"""E3: remove one selector component at a time on the same EVAL photographs.

The claim tested here is that the *adaptive gate* is what handles curvature:
turning it into either a fixed branch should move Acc@5 back toward that branch,
while the hood-tail correction and the gates should mainly affect endpoints.
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from shared import (PALETTE, TIERS, aggregate_scope, arguments, draw_frame,
                    draw_lanes, image_brightness, plt, read_locked, save_plot, save_rows, score)
from ha.baseline import hough_baseline
from ha.proposed import hyperbola_ransac
from lane_curvature.baselines import b0, b1
from lane_curvature.features import observe
from lane_curvature.proposed import proposed
from linh_.method import select, tail_shrink

MAIN = ["B0", "P_raw", "HA_hyperbola", "Linh", "Linh_no_far", "Linh_no_geometry",
        "Linh_no_tail", "Linh_p_only", "Linh_hyperbola_only"]


def main() -> None:
    args, samples = arguments("e3", "eval")
    selector, p_config, ha_config = read_locked(args.params)
    rows = []
    for index, sample in enumerate(samples, 1):
        image = sample.read_image()
        observed = observe(image)
        brightness = image_brightness(image)
        p = proposed(observed, p_config).x
        ha = hyperbola_ransac(image, cfg=ha_config)
        b1_curve = b1(observed)
        curves = {
            "B0": b0(observed),
            "B1": b1_curve,
            "P_raw": p,
            "P_tail": tail_shrink(p, selector),
            "HA_hough": hough_baseline(image),
            "HA_hyperbola": ha,
        }
        variants = {
            "Linh": selector,
            "Linh_no_tail": replace(selector, use_tail=False),
            "Linh_no_far": replace(selector, use_far=False),
            "Linh_no_geometry": replace(selector, use_geometry=False),
            "Linh_hyperbola_only": replace(selector, force="hyperbola"),
            "Linh_p_only": replace(selector, force="p"),
        }
        for name, config in variants.items():
            curves[name] = select(observed, image, p=p, ha=ha, b1_curve=b1_curve, config=config)[0]
        for method, curve in curves.items():
            rows.append(score(sample, method, curve, brightness=brightness))
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)

    frame = save_rows(rows, args.output_dir)
    summary = aggregate_scope(frame, ["tier", "method"])
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    print(summary[summary.scope == "all"].round(4).to_string(index=False), flush=True)

    main_rows = frame[frame.method.isin(MAIN)]
    delta = delta_pp(main_rows)
    delta.to_csv(args.output_dir / "delta_from_linh_pp.csv")
    plot_ablation(main_rows, args.output_dir)
    plot_examples(samples, frame, selector, p_config, ha_config, args.output_dir)


def delta_pp(frame: pd.DataFrame) -> pd.DataFrame:
    table = frame.groupby(["tier", "method"], observed=True).acc5.mean().unstack()
    table = table.reindex(TIERS)
    return (table.subtract(table["Linh"], axis=0) * 100).round(3)


def plot_ablation(frame: pd.DataFrame, output_dir) -> None:
    table = frame.groupby(["tier", "method"], observed=True).acc5.mean().unstack().reindex(TIERS)
    order = [method for method in MAIN if method in table.columns]
    table = table[order] * 100
    figure, axis = plt.subplots(figsize=(11.5, 4.8), layout="constrained")
    table.plot(kind="bar", ax=axis, width=0.84, rot=0,
               color=[PALETTE.get(method, "#9aa0a6") for method in table.columns])
    axis.set(xlabel="CULane curvature tier", ylabel="Acc@5 (%)", ylim=(0, 80),
             title="E3: component ablation on the same 400 EVAL frames")
    axis.legend(ncol=3, frameon=False, fontsize=8)
    save_plot(figure, output_dir / "ablation.png")


def plot_examples(samples, frame, selector, p_config, ha_config, output_dir) -> None:
    chosen = frame[(frame.method == "Linh") & (frame.tier == "mild_curve")].copy()
    chosen = chosen.sort_values("acc5", ascending=False).head(1)
    sample = next(sample for sample in samples if sample.source == chosen.source.iloc[0])
    image = sample.read_image()
    observed = observe(image)
    p = proposed(observed, p_config).x
    ha = hyperbola_ransac(image, cfg=ha_config)
    b1_curve = b1(observed)
    variants = {
        "B0": b0(observed),
        "P_raw": p,
        "HA_hyperbola": ha,
        "Linh": select(observed, image, p=p, ha=ha, b1_curve=b1_curve, config=selector)[0],
        "Linh_p_only": select(observed, image, p=p, ha=ha, b1_curve=b1_curve,
                              config=replace(selector, force="p"))[0],
        "Linh_hyperbola_only": select(observed, image, p=p, ha=ha, b1_curve=b1_curve,
                                      config=replace(selector, force="hyperbola"))[0],
    }
    figure, axes = plt.subplots(1, 6, figsize=(19, 3.3), layout="constrained")
    for axis, (name, curve) in zip(axes, variants.items()):
        measured = score(sample, name, curve)
        draw_frame(axis, image, f"{name} | Acc@5 {measured['acc5']:.0%}")
        draw_lanes(axis, sample.truth, PALETTE["truth"], linestyle="--", width=1.2)
        draw_lanes(axis, curve, PALETTE.get(name, "#ffffff"), width=1.4)
    figure.suptitle(f"E3 branch behaviour on a mild-curve frame | sagitta {sample.sagitta:.2f} px")
    save_plot(figure, output_dir / "branch_example.png")


if __name__ == "__main__":
    main()
