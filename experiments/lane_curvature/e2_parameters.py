"""E2: parameter sensitivity, intermediate images and DEV-only P selection."""

from dataclasses import asdict
import json

import numpy as np
import pandas as pd

from shared import (COLORS, TIERS, arguments, draw_comparison, draw_frame, draw_lanes,
                    plt, save_plot, score, summarize)
from lane_curvature import PConfig, ROWS, observe
from lane_curvature.features import BLOCKS, SIZE
from lane_curvature.proposed import candidates, select


COUPLINGS = (0., 2., 8.)
GAINS = (.010, .018, .030)
RIDGE_SCALES = (.75, 1., 1.5)
HUBER_LIMITS = (2., 3., 5.)


def main():
    args, samples = arguments("e2", "dev", accept_params=False)
    rows = []
    for sample in samples:
        image = sample.read_image()
        observed = observe(image)
        fits = candidates(observed, couplings=COUPLINGS)
        rows.append(score(sample, "B0", fits["line"].x, family="baseline", value=0., coupling=0., gain=0.))
        for coupling in COUPLINGS:
            for gain in GAINS:
                config = PConfig(coupling, gain)
                chosen = select(fits, config)
                rows.append(score(sample, "P", chosen.x, family="P_grid", value=0., coupling=coupling,
                                  gain=gain, selected_model=chosen.model))
        for family, settings in (("ridge_scale", RIDGE_SCALES), ("huber_px", HUBER_LIMITS)):
            for value in settings:
                adjusted = fits
                if family == "ridge_scale" and value != 1.:
                    adjusted = candidates(observe(image, ridge_scale=value))
                if family == "huber_px" and value != 3.:
                    adjusted = candidates(observed, huber_px=value)
                chosen = select(adjusted, PConfig())
                rows.append(score(sample, "P", chosen.x, family=family, value=value,
                                  coupling=2., gain=.018, selected_model=chosen.model))
    per_image = pd.DataFrame(rows)
    per_image.to_csv(args.output_dir / "per_image.csv", index=False)
    summary = summarize(per_image, ["family", "value", "coupling", "gain", "tier", "method"])
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    chosen, ranking, floor = choose_dev_config(summary)
    ranking.to_csv(args.output_dir / "ranking.csv", index=False)
    (args.output_dir / "selected_params.json").write_text(
        json.dumps(dict(split="dev", dev_images=len(samples), parameters=asdict(chosen),
                        near_straight_floor=float(floor), guard_satisfied=bool(ranking.iloc[0].guard)), indent=2) + "\n",
        encoding="utf-8",
    )
    print(ranking.round(4).to_string(index=False), flush=True)
    print(f"Locked on DEV: {chosen}", flush=True)
    clear = [sample for sample in samples if sample.tier == "clear_curve"]
    median = np.median([sample.sagitta for sample in clear])
    sample = min(clear, key=lambda sample: abs(sample.sagitta - median))
    stage_figure(sample, chosen, args.output_dir)
    parameter_figure(sample, args.output_dir)


def choose_dev_config(summary):
    baseline = summary[(summary.family == "baseline") & (summary.tier == TIERS[0])].iloc[0]
    floor = baseline.acc5 - .02
    grid = summary[summary.family == "P_grid"]
    scores = grid.pivot(index=["coupling", "gain"], columns="tier", values="acc5").reset_index()
    scores["mean_acc5"] = scores[list(TIERS)].mean(axis=1)
    scores["guard"] = scores[TIERS[0]] >= floor
    # An admissible configuration prioritizes clear curves. Otherwise report the strongest straight result.
    scores["selection_score"] = np.where(scores.guard, scores[TIERS[2]], scores[TIERS[0]])
    scores = scores.sort_values(["guard", "selection_score", "mean_acc5", "coupling", "gain"],
                                ascending=[False, False, False, True, True]).reset_index(drop=True)
    first = scores.iloc[0]
    return PConfig(float(first.coupling), float(first.gain)), scores, floor


def stage_figure(sample, config, output):
    image = sample.read_image()
    observed = observe(image)
    fits = candidates(observed, couplings=(config.coupling,))
    chosen = select(fits, config)
    figure, axes = plt.subplots(2, 3, figsize=(13, 5.8), layout="constrained")
    draw_frame(axes[0, 0], image, "Input")
    heatmap = axes[0, 1].imshow(observed.ridge, cmap="inferno", aspect="auto",
                               extent=(0, SIZE[0], ROWS[-1], ROWS[0]))
    axes[0, 1].set(title="White/yellow ridge response", xlabel="x (px)", ylabel="y (px)")
    figure.colorbar(heatmap, ax=axes[0, 1], shrink=.75)
    draw_frame(axes[0, 2], image, "Search guides and observed points")
    draw_lanes(axes[0, 2], observed.guides, COLORS["B0"], linestyle="--")
    for lane in observed.points:
        axes[0, 2].scatter(lane.x, ROWS[lane.rows], c=COLORS["truth"], s=10)
    draw_frame(axes[1, 0], image, "Held-out band used for validation")
    held = ROWS[BLOCKS == 3]
    axes[1, 0].axhspan(held[0] - 2.5, held[-1] + 2.5, alpha=.35, color=COLORS["truth"])
    evidence = axes[1, 1]
    for key, fit in fits.items():
        label = "line" if key == "line" else "independent" if key == "independent" else f"paired {key:g}"
        left = evidence.plot(ROWS, fit.evidence[0], label=f"{label}, left")[0]
        evidence.plot(ROWS, fit.evidence[1], color=left.get_color(), linestyle="--", label=f"{label}, right")
    evidence.set(title="Out-of-band ridge evidence", xlabel="y (px)", ylabel="score")
    evidence.legend(fontsize=6, ncol=2, frameon=False)
    draw_comparison(axes[1, 2], image, sample.truth, chosen.x, "P", f"Final | {chosen.model}")
    figure.suptitle(f"DEV | {sample.image.stem} | C={sample.sagitta:.1f} px")
    save_plot(figure, output / "pipeline_stages.png")


def parameter_figure(sample, output):
    image = sample.read_image()
    normal = observe(image)
    fits = candidates(normal, couplings=COUPLINGS)
    figure, axes = plt.subplots(4, 3, figsize=(11, 8), layout="constrained")
    for row, (parameter, values) in zip(axes, (("coupling", COUPLINGS), ("min_gain", GAINS),
                                                ("ridge_scale", RIDGE_SCALES), ("huber_px", HUBER_LIMITS))):
        for axis, value in zip(row, values):
            config = PConfig(**{parameter: value}) if parameter in ("coupling", "min_gain") else PConfig()
            adjusted = fits
            if parameter == "ridge_scale":
                adjusted = candidates(observe(image, ridge_scale=value))
            if parameter == "huber_px":
                adjusted = candidates(normal, huber_px=value)
            choice = select(adjusted, config)
            result = score(sample, "P", choice.x)
            draw_comparison(axis, image, sample.truth, choice.x, "P",
                            f"{parameter}={value:g} | {choice.model} | {result['acc5']:.0%}")
    figure.suptitle("DEV parameter sensitivity | dashed cyan = annotation")
    save_plot(figure, output / "parameters.png")


if __name__ == "__main__":
    main()
