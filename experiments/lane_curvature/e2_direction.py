"""Calibrate local tangent agreement on independently split DEV frames."""

from dataclasses import asdict, replace
import json

import pandas as pd

from e2_paths import LEVELS, PREVIOUS
from e4_breakpoint import impose_bend, select_base_frames
from shared import SCREENED, TIERS, arguments, read_config, score, summarize
from lane_curvature import observe, proposed
from lane_curvature.curve_path import path_evidence, select_paths
from lane_curvature.directional_evidence import directional_gain, tangent_field
from lane_curvature.features import ROWS, WIDE_ROWS
from lane_curvature.proposed import perspective_candidate, stripe_bank
from lane_curvature.stripe_evidence import stripe_centers


WEIGHTS = (.40, .75)
MARGINS = (.010, .025, .050, .080)
KEYS = ["direction_weight", "direction_margin"]


def measure(sample, image, truth, level, config):
    observed = observe(image)
    reference = proposed(observed, config).x
    field = tangent_field(observed.image)
    centers = stripe_centers(observed.image)
    bank = stripe_bank(observed, centers, 1.)
    evidence = path_evidence(observed, centers)
    baseline = score(sample, "P_stripe", reference, truth=truth, level=level)
    yield dict(baseline, direction_weight=0., direction_margin=0.)
    for weight in WEIGHTS:
        candidate = perspective_candidate(bank, replace(config, near_weight=config.stripe_near_weight),
                                          orientation=field, direction_weight=weight).x
        gains = directional_gain(reference, candidate, evidence, field[:, WIDE_ROWS.searchsorted(ROWS[0]):])
        for margin in MARGINS:
            refined = select_paths(reference, candidate, gains, margin)
            result = baseline if refined is reference else score(sample, "P", refined, truth=truth, level=level)
            yield dict(result, method="P", direction_weight=weight, direction_margin=margin)


def main():
    args, samples = arguments("direction_candidate/e2", "dev")
    config = replace(read_config(args.params or PREVIOUS), direction_weight=0.)
    rows = []
    for i, sample in enumerate(samples, 1):
        rows.extend(measure(sample, sample.read_image(), sample.truth, -1, config))
        if i % 100 == 0:
            print(f"DEV {i}/{len(samples)}", flush=True)
    base = select_base_frames([sample for sample in samples if sample.visibility == SCREENED])
    for sample in base:
        image = sample.read_image()
        for level in LEVELS:
            altered, truth = impose_bend(image, sample.truth, level)
            rows.extend(measure(sample, altered, truth, level, config))
    frame = pd.DataFrame(rows)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)
    real = summarize(frame[frame.level < 0], [*KEYS, "tier"])
    controlled = summarize(frame[frame.level >= 0], [*KEYS, "level"])
    real.to_csv(args.output_dir / "summary.csv", index=False)
    controlled.to_csv(args.output_dir / "controlled_summary.csv", index=False)
    ranked = real.pivot(index=KEYS, columns="tier", values="acc5")
    ranked["endpoint"] = real[real.tier == TIERS[-1]].set_index(KEYS).endpoint_cap50
    sweep = controlled.pivot(index=KEYS, columns="level", values="acc5")
    ranked["zero"] = sweep[0]
    ranked["warp"] = sweep[list(LEVELS[1:])].mean(axis=1)
    baseline = ranked.loc[0., 0.]
    ranked["guard"] = ((ranked[TIERS[0]] >= baseline[TIERS[0]] - .005)
                       & (ranked[TIERS[1]] >= baseline[TIERS[1]] - .005)
                       & (ranked[TIERS[-1]] >= baseline[TIERS[-1]])
                       & (ranked.endpoint <= baseline.endpoint)
                       & (ranked.zero >= baseline.zero - .01))
    ranked["objective"] = .60 * ranked[TIERS[-1]] + .40 * ranked.warp
    ranked = ranked.reset_index().sort_values(["guard", "objective", "endpoint"], ascending=[False, False, True])
    ranked.to_csv(args.output_dir / "ranking.csv", index=False)
    best = ranked.iloc[0]
    params = dict(asdict(config), **{key: float(best[key]) for key in KEYS})
    lock = dict(split="dev", dev_images=len(samples), controlled_clips=len(base), controlled_levels=LEVELS,
                guard_satisfied=bool(best.guard), parameters=params)
    (args.output_dir / "selected_params.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    print(ranked.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
