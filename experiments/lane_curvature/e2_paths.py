"""Calibrate the row-linked refinement on real and warped DEV only."""

import pandas as pd

from e4_breakpoint import impose_bend, select_base_frames
from shared import ROOT, SCREENED, TIERS, arguments, read_config, score, summarize
from lane_curvature import observe, proposed
from lane_curvature.curve_path import path_evidence, path_gain, refine_paths, select_paths
from lane_curvature.stripe_evidence import stripe_centers


PREVIOUS = ROOT / "experiments/outputs/lane_curvature/final/e2/selected_params.json"
LEVELS = (0, 8, 12, 16, 20, 32)
RADII = (12, 24, 36)
MARGINS = (.005, .015, .030, .050, .080)
KEYS = ["path_radius", "path_margin"]


def measure(sample, image, truth, level, config):
    observation = observe(image)
    reference = proposed(observation, config).x
    evidence = path_evidence(observation, stripe_centers(observation.image))
    baseline = score(sample, "P_stripe", reference, truth=truth, level=level)
    yield dict(baseline, path_radius=0, path_margin=0.)
    for radius in RADII:
        candidate = refine_paths(reference, evidence, radius)
        gains = path_gain(evidence, reference, candidate)
        for margin in MARGINS:
            refined = select_paths(reference, candidate, gains, margin)
            result = baseline if refined is reference else score(sample, "P", refined, truth=truth, level=level)
            yield dict(result, method="P", path_radius=radius, path_margin=margin)


def rank(real, controlled):
    result = real.pivot(index=KEYS, columns="tier", values="acc5")
    result["endpoint"] = real[real.tier == TIERS[-1]].set_index(KEYS).endpoint_cap50
    sweep = controlled.pivot(index=KEYS, columns="level", values="acc5")
    result["zero"] = sweep[0]
    result["warp"] = sweep[list(LEVELS[1:])].mean(axis=1)
    baseline = result.loc[0, 0.]
    result["guard"] = ((result[TIERS[0]] >= baseline[TIERS[0]] - .005)
                       & (result[TIERS[1]] >= baseline[TIERS[1]] - .005)
                       & (result[TIERS[-1]] >= baseline[TIERS[-1]])
                       & (result.endpoint <= baseline.endpoint)
                       & (result.zero >= baseline.zero - .01))
    result["objective"] = .60 * result[TIERS[-1]] + .40 * result.warp
    return result.reset_index().sort_values(["guard", "objective", "endpoint"], ascending=[False, False, True])


def main():
    args, samples = arguments("path_candidate/e2", "dev")
    config = read_config(args.params or PREVIOUS)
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
    ranked = rank(real, controlled)
    ranked.to_csv(args.output_dir / "ranking.csv", index=False)
    print(ranked.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
