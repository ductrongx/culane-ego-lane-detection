"""Tune the paint-center hypothesis using real and warped DEV frames."""

from dataclasses import asdict, replace
from itertools import product
import json

import numpy as np
import pandas as pd

from e4_breakpoint import impose_bend, select_base_frames
from shared import (ROOT, SCREENED, TIERS, arguments, draw_comparison, draw_frame, plt,
                    read_config, save_plot, score, summarize)
from lane_curvature import observe, proposed
from lane_curvature.proposed import accepts_stripe, perspective_candidate, ridge_pair, stripe_agreement, stripe_bank
from lane_curvature.stripe_evidence import stripe_centers


PREVIOUS = ROOT / "experiments/outputs/lane_curvature/e2/selected_params.json"
SWEEP = (0, 8, 12, 16, 20)
GRID = {"stripe_mix": (.35, .70, 1.), "stripe_near_weight": (.12, .20, .28),
        "stripe_margin": (.01, .035, .06)}


def measure(sample, image, truth, config, level=-1):
    observed = observe(image)
    ref = ridge_pair(observed, config)
    centers = stripe_centers(observed.image)
    old_score = score(sample, "P_ridge", ref.x, truth=truth, level=level)
    yield dict(old_score, **dict.fromkeys(GRID, 0.), switched=False)
    for mix in GRID["stripe_mix"]:
        alt = stripe_bank(observed, centers, mix)
        for near in GRID["stripe_near_weight"]:
            bank = replace(config, near_weight=near)
            candidate = perspective_candidate(alt, bank)
            evidence = stripe_agreement(observed, alt, ref.x, candidate.x)
            new_score = score(sample, "P", candidate.x, truth=truth, level=level)
            for margin in GRID["stripe_margin"]:
                use = accepts_stripe(evidence, margin)
                yield dict(new_score if use else old_score, method="P", stripe_mix=mix, stripe_near_weight=near,
                           stripe_margin=margin, switched=use)


def rank(real, controlled):
    keys = list(GRID)
    result = real.pivot(index=keys, columns="tier", values="acc5")
    result["clear_endpoint_px"] = real[real.tier == TIERS[2]].set_index(keys).endpoint_cap50
    sweep = controlled.pivot(index=keys, columns="level", values="acc5")
    result["zero"] = sweep[0]
    result["control_curve"] = sweep[list(SWEEP[1:])].mean(axis=1)
    seed = result.loc[(0., 0., 0.)]
    result["guard"] = ((result[TIERS[0]] >= seed[TIERS[0]] - .01)
                       & (result[TIERS[1]] >= seed[TIERS[1]] - .01)
                       & (result[TIERS[2]] >= seed[TIERS[2]])
                       & (result.clear_endpoint_px <= seed.clear_endpoint_px)
                       & (result.zero >= seed.zero - .01))
    result["score"] = (result[TIERS[2]] + result.control_curve) / 2
    return result.reset_index().sort_values(["guard", "score", "clear_endpoint_px"],
                                           ascending=[False, False, True], ignore_index=True)


def plot_pipeline(samples, raw, config, output):
    all_real = raw[raw.level < 0]
    prior = all_real[all_real.method == "P_ridge"].set_index("source")
    rows = all_real[all_real.method == "P"]
    for name in GRID:
        rows = rows[rows[name] == getattr(config, name)]
    gains = rows[rows.tier == TIERS[2]].set_index("source").acc5 - prior.acc5
    source = gains.idxmax() if gains.notna().any() else next(s.source for s in samples if s.tier == TIERS[2])
    sample = next(s for s in samples if s.source == source)
    image = sample.read_image()
    observed = observe(image)
    old, new = ridge_pair(observed, config), proposed(observed, config)
    centers = stripe_centers(observed.image)
    figure, axes = plt.subplots(2, 3, figsize=(12, 5), layout="constrained")
    draw_frame(axes[0, 0], image, "DEV input")
    axes[0, 1].imshow(observed.wide_ridge, aspect="auto", cmap="inferno")
    axes[0, 1].set_title("Ridge evidence")
    axes[0, 2].imshow(centers, aspect="auto", cmap="inferno")
    axes[0, 2].set_title("Top-hat stripe centers")
    draw_comparison(axes[1, 0], image, sample.truth, old.x, "P", "Previous P · ridge pair")
    draw_comparison(axes[1, 1], image, sample.truth, new.x, "P", "Final P · verified pair")
    sensitivity = all_real[
        (all_real.tier == TIERS[2]) & (all_real.method == "P")
        & (all_real.stripe_near_weight == config.stripe_near_weight)
        & (all_real.stripe_margin == config.stripe_margin)]
    axes[1, 2].plot(sensitivity.groupby("stripe_mix").acc5.mean().mul(100), marker="o")
    axes[1, 2].set(xlabel="Stripe center weight", ylabel="Clear curve Acc@5 (%)")
    save_plot(figure, output / "pipeline_stages.png")


def main():
    args, samples = arguments("final/e2", "dev")
    previous = replace(read_config(args.params or PREVIOUS), stripe_mix=0.)
    base = select_base_frames([sample for sample in samples if sample.visibility == SCREENED])
    if not base:
        raise ValueError("E2 requires at least one supported DEV clip.")
    rows = []
    for index, sample in enumerate(samples, start=1):
        rows.extend(measure(sample, sample.read_image(), sample.truth, previous))
        if index % 100 == 0:
            print(f"DEV {index}/{len(samples)}", flush=True)
    for sample in base:
        image = sample.read_image()
        for level in SWEEP:
            altered, truth = impose_bend(image, sample.truth, level)
            rows.extend(measure(sample, altered, truth, previous, level))
    frame = pd.DataFrame(rows)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)
    real = summarize(frame[frame.level < 0], [*GRID, "tier"])
    controlled = summarize(frame[frame.level >= 0], [*GRID, "level"])
    real.to_csv(args.output_dir / "summary.csv", index=False)
    controlled.to_csv(args.output_dir / "controlled_summary.csv", index=False)
    ranked = rank(real, controlled)
    ranked.to_csv(args.output_dir / "ranking.csv", index=False)
    best = ranked.iloc[0]
    chosen = replace(previous, **{key: float(best[key]) for key in GRID}) if best.stripe_mix else previous
    lock = dict(split="dev", dev_images=len(samples), controlled_clips=len(base), controlled_levels=SWEEP,
                guard_satisfied=bool(best.guard), parameters=asdict(chosen))
    (args.output_dir / "selected_params.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(ranked.head(8).round(4).to_string(index=False), flush=True)
    print(chosen, flush=True)
    plot_pipeline(samples, frame, chosen, args.output_dir)


if __name__ == "__main__":
    main()
