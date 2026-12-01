"""Select the far-end join and evidence threshold using only DEV labels."""

from dataclasses import asdict, replace
import json

import pandas as pd

from e4_breakpoint import impose_bend, select_base_frames
from shared import ROOT, SCREENED, TIERS, arguments, read_config, score, summarize
from lane_curvature import observe, proposed
from lane_curvature.far_curve import choose_far, far_candidates, far_evidence


PREVIOUS = ROOT / "experiments/outputs/lane_curvature/direction_candidate/e2/selected_params.json"
JOINS = (240, 250, 260)
MARGINS = (.20, .30, .40, .50)
LEVELS = (0, 8, 12, 20, 32)
PARAMETERS = ["far_join", "far_margin"]


def measure(sample, image, truth, level, config):
    observed = observe(image)
    seed = proposed(observed, config).x
    evidence = far_evidence(observed.image)
    prior = score(sample, "P_direction", seed, truth=truth, level=level)
    yield dict(prior, far_join=0, far_margin=0., corrected=False)
    for join in JOINS:
        candidates, gains = far_candidates(seed, evidence, join)
        for margin in MARGINS:
            lanes = choose_far(seed, candidates, gains, margin)
            result = prior if lanes is seed else score(sample, "P", lanes, truth=truth, level=level)
            yield dict(result, method="P", far_join=join, far_margin=margin, corrected=lanes is not seed)


def main():
    args, samples = arguments("far_endpoint/e2", "dev")
    config = replace(read_config(args.params or PREVIOUS), far_join=0)
    results = []
    for i, sample in enumerate(samples, 1):
        results.extend(measure(sample, sample.read_image(), sample.truth, -1, config))
        if i % 100 == 0:
            print(f"DEV {i}/{len(samples)}", flush=True)
    clips = select_base_frames([sample for sample in samples if sample.visibility == SCREENED])
    for sample in clips:
        image = sample.read_image()
        for level in LEVELS:
            deformed, truth = impose_bend(image, sample.truth, level)
            results.extend(measure(sample, deformed, truth, level, config))
    frame = pd.DataFrame(results)
    real = summarize(frame[frame.level < 0], [*PARAMETERS, "tier"])
    controls = summarize(frame[frame.level >= 0], [*PARAMETERS, "level"])
    real.to_csv(args.output_dir / "summary.csv", index=False)
    controls.to_csv(args.output_dir / "controlled_summary.csv", index=False)
    ranked = real.pivot(index=PARAMETERS, columns="tier", values="acc5")
    endpoint = real[real.tier == TIERS[-1]].set_index(PARAMETERS)
    ranked["clear_far_px"] = endpoint.far_endpoint_cap50
    ranked["clear_endpoint_px"] = endpoint.endpoint_cap50
    ranked["clear_corrections"] = frame[(frame.level < 0) & (frame.tier == TIERS[-1])].groupby(PARAMETERS).corrected.sum()
    sweep = controls.pivot(index=PARAMETERS, columns="level", values="acc5")
    ranked["zero"] = sweep[0]
    ranked["warped_acc5"] = sweep[list(LEVELS[1:])].mean(axis=1)
    reference = ranked.loc[0, 0.]
    ranked["guard"] = ((ranked[TIERS[0]] >= reference[TIERS[0]] - .005)
                       & (ranked[TIERS[1]] >= reference[TIERS[1]] - .005)
                       & (ranked[TIERS[-1]] >= reference[TIERS[-1]] - .005)
                       & (ranked.clear_endpoint_px <= reference.clear_endpoint_px)
                       & (ranked.zero >= reference.zero - .01)
                       & (ranked.warped_acc5 >= reference.warped_acc5 - .01))
    ranked = ranked.reset_index().sort_values(["guard", "clear_far_px", "clear_curve"],
                                             ascending=[False, True, False])
    ranked.to_csv(args.output_dir / "ranking.csv", index=False)
    best = ranked.iloc[0]
    parameters = dict(asdict(config), far_join=int(best.far_join), far_margin=float(best.far_margin))
    payload = dict(split="dev", dev_images=len(samples), controlled_clips=len(clips), controlled_levels=LEVELS,
                   guard_satisfied=bool(best.guard), parameters=parameters)
    (args.output_dir / "selected_params.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(ranked.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
