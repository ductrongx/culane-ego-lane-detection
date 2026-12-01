"""E2: choose the evidence-gated curvature branch using DEV only."""

from dataclasses import asdict, replace
from itertools import product
import json

import numpy as np
import pandas as pd

from e4_breakpoint import impose_bend, select_base_frames
from shared import SCREENED, TIERS, arguments, draw_comparison, plt, save_plot, score, summarize
from lane_curvature import PConfig, b0, observe, proposed
from lane_curvature.proposed import ENDPOINT_CONFIG, choose_supported_curve, endpoint_p, prepare, select


GRID = {"pair_weight": (.12, .24), "fan_weight": (0., .12, .40, .80),
        "paint_mix": (0., .25, .55), "curve_limit": (24,),
        "curve_penalty": (.015, .04), "curve_margin": (0., .015)}
DEV_SWEEP = (0, 8, 12, 16)


def main():
    args, samples = arguments("research_perspective/e2", "dev", accept_params=False)
    base = select_base_frames([sample for sample in samples if sample.visibility == SCREENED])
    if not base:
        raise ValueError("DEV selection requires a supported near-straight frame for the controlled check.")
    rows = []
    for sample in samples:
        rows.extend(measure(sample, sample.read_image(), sample.truth))
    for sample in base:
        image = sample.read_image()
        for level in DEV_SWEEP:
            warped, label = impose_bend(image, sample.truth, level)
            rows.extend(measure(sample, warped, label, level=level))
    frame = pd.DataFrame(rows)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)
    real = frame[frame.level < 0]
    control = frame[frame.level >= 0]
    summary = summarize(real, [*GRID, "tier", "method"])
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    controlled = summarize(control, [*GRID, "level", "method"])
    controlled.to_csv(args.output_dir / "controlled_summary.csv", index=False)
    chosen = lock_configuration(summary, controlled, args.output_dir, len(samples), len(base))
    plot_example(samples, real, chosen, args.output_dir)


def lock_configuration(summary, controlled, output, dev_images, controlled_clips):
    ranking, floors = rank(summary, controlled)
    ranking.to_csv(output / "ranking.csv", index=False)
    best = ranking.iloc[0]
    settings = ({key: float(best[key]) for key in GRID} if best.curve_limit
                else dict(pair_weight=.12, fan_weight=0., paint_mix=0., curve_limit=0,
                          curve_penalty=0., curve_margin=0.))
    settings["curve_limit"] = int(settings["curve_limit"])
    chosen = replace(PConfig(), verify_pair=False, **settings)
    payload = dict(split="dev", dev_images=dev_images, controlled_clips=controlled_clips,
                   controlled_levels=DEV_SWEEP, parameters=asdict(chosen), guard_floors=floors,
                   guard_satisfied=bool(best.guard))
    (output / "selected_params.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(ranking.head(8).round(4).to_string(index=False), flush=True)
    print(f"Locked on DEV: {chosen}", flush=True)
    return chosen


def measure(sample, image, truth, *, level=-1):
    observed = observe(image)
    common = ENDPOINT_CONFIG
    fits = {mix: prepare(observed, max(GRID["curve_limit"]), common.near_weight,
                         wide=common.wide_search, paint_mix=mix) for mix in GRID["paint_mix"]}
    bank, prior = fits[0.]
    seed = select(bank, common, prior=prior, subpixel=True)
    absent = dict.fromkeys(GRID, 0)
    yield score(sample, "P_endpoint", seed.x, truth=truth, level=level, **absent, switched=False)
    yield score(sample, "B0", b0(observed), truth=truth, level=level, **absent, switched=False)
    for pair, fan, mix in product(GRID["pair_weight"], GRID["fan_weight"], GRID["paint_mix"]):
        bank, prior = fits[mix]
        model = replace(common, pair_weight=pair, fan_weight=fan)
        seed = select(bank, model, prior=prior, subpixel=True)
        for limit, penalty in product(GRID["curve_limit"], GRID["curve_penalty"]):
            branch = replace(model, bend_limit=limit, bend_penalty=penalty)
            candidate = select(bank, branch, prior=prior, subpixel=True)
            for margin in GRID["curve_margin"]:
                choice = choose_supported_curve(observed, seed, candidate, margin)
                yield score(sample, "P", choice.x, truth=truth, level=level, pair_weight=pair, fan_weight=fan,
                            paint_mix=mix, curve_limit=limit, curve_penalty=penalty, curve_margin=margin,
                            switched=choice is not seed)


def rank(summary, controlled):
    keys = list(GRID)
    old = summary[summary.method == "P_endpoint"].set_index("tier")
    base = controlled[controlled.method == "P_endpoint"].set_index("level")
    floors = dict(near_straight_acc5=float(old.loc[TIERS[0], "acc5"] - .01),
                  mild_curve_acc5=float(old.loc[TIERS[1], "acc5"] - .01),
                  clear_curve_acc5=float(old.loc[TIERS[2], "acc5"]),
                  clear_endpoint_px=float(old.loc[TIERS[2], "endpoint_cap50"]),
                  control_zero_acc5=float(base.loc[0, "acc5"] - .01))
    real = summary[summary.method != "B0"]
    controls = controlled[controlled.method != "B0"]
    results = real.pivot(index=keys, columns="tier", values="acc5")
    results["clear_endpoint_px"] = real[real.tier == TIERS[2]].set_index(keys).endpoint_cap50
    scores = controls.pivot(index=keys, columns="level", values="acc5")
    results["control_zero"] = scores[0]
    results["mean_control_curve"] = scores[list(DEV_SWEEP[1:])].mean(axis=1)
    results["selection_score"] = (results[TIERS[2]] + results.mean_control_curve) / 2
    results["guard"] = ((results[TIERS[0]] >= floors["near_straight_acc5"])
                        & (results[TIERS[1]] >= floors["mild_curve_acc5"])
                        & (results[TIERS[2]] >= floors["clear_curve_acc5"])
                        & (results.clear_endpoint_px <= floors["clear_endpoint_px"])
                        & (results.control_zero >= floors["control_zero_acc5"]))
    results["mean_acc5"] = results[list(TIERS)].mean(axis=1)
    return results.reset_index().sort_values(
        ["guard", "selection_score", "clear_endpoint_px", "mean_acc5", *keys],
        ascending=[False, False, True, False, *([True] * len(keys))], ignore_index=True), floors


def plot_example(samples, frame, config, output):
    old = frame[frame.method == "P_endpoint"].set_index("source")
    selected = frame.method == "P"
    for key in GRID:
        selected &= frame[key] == getattr(config, key)
    chosen = frame[selected] if config.curve_limit else old.reset_index()
    gains = chosen[chosen.tier == TIERS[2]].set_index("source").acc5 - old.acc5
    sample = next(sample for sample in samples if sample.source == gains.idxmax())
    image = sample.read_image()
    observed = observe(image)
    seed = endpoint_p(observed)
    current = proposed(observed, config)
    figure, axes = plt.subplots(1, 3, figsize=(12, 2.6), layout="constrained")
    for axis, prediction, method, name in zip(axes, (b0(observed), seed.x, current.x), ("B0", "P", "P"),
                                             ("B0", "P endpoint", "P gated branch")):
        measured = score(sample, method, prediction)
        draw_comparison(axis, image, sample.truth, prediction, method, f"{name} | Acc@5 {measured['acc5']:.0%}")
    figure.suptitle(f"Selected DEV example | dashed cyan = annotation | sagitta {sample.sagitta:.1f}px")
    save_plot(figure, output / "pipeline_stages.png")
    figure, axis = plt.subplots(figsize=(7.2, 3.7), layout="constrained")
    kept = frame[(frame.tier == TIERS[2]) & (frame.method == "P")
                 & (frame.pair_weight == config.pair_weight) & (frame.paint_mix == config.paint_mix)
                 & (frame.curve_penalty == (config.curve_penalty or .015))]
    for margin, options in kept.groupby("curve_margin"):
        by_fan = options.groupby("fan_weight").acc5.mean()
        axis.plot(by_fan.index, 100 * by_fan, marker="o", label=f"evidence margin {margin:g}")
    axis.set(xlabel="Perspective taper weight", ylabel="Clear-curve DEV Acc@5 (%)")
    axis.legend(frameon=False)
    save_plot(figure, output / "parameters.png")


if __name__ == "__main__":
    main()
