"""Lock the final pair verification on DEV against the previous P."""

from dataclasses import asdict, replace
from itertools import product
import json

import numpy as np
import pandas as pd

from e2_parameters import DEV_SWEEP
from e4_breakpoint import impose_bend, select_base_frames
from shared import ROOT, SCREENED, TIERS, arguments, read_config, score, summarize
from lane_curvature import observe
from lane_curvature.proposed import accepts_pair, compare_pair_evidence, endpoint_p, perspective_candidate


GRID = {"margin": (0., .02, .04), "near_gain": (0., .03, .06), "max_offset": (12., 22., 35.)}
PERSPECTIVE_PARAMS = ROOT / "experiments/outputs/lane_curvature/research_perspective/e2/selected_params.json"


def measure(sample, image, truth, candidate_config, level=-1):
    observed = observe(image)
    reference = endpoint_p(observed).x
    candidate = perspective_candidate(observed, candidate_config).x
    evidence = compare_pair_evidence(observed, reference, candidate)
    different = not np.array_equal(reference, candidate)
    base = score(sample, "P_endpoint", reference, truth=truth, level=level)
    alternate = score(sample, "P", candidate, truth=truth, level=level)
    yield dict(base, **dict.fromkeys(GRID, -1.), switched=False)
    for values in product(*GRID.values()):
        params = dict(zip(GRID, values))
        switched = different and accepts_pair(evidence, **params)
        yield dict(alternate if switched else base, method="P", **params, switched=switched)


def rank(frame):
    params = list(GRID)
    real = summarize(frame[frame.level < 0], [*params, "tier"])
    controlled = summarize(frame[frame.level >= 0], [*params, "level"])
    results = real.pivot(index=params, columns="tier", values="acc5")
    results["clear_endpoint_px"] = real[real.tier == TIERS[2]].set_index(params).endpoint_cap50
    by_level = controlled.pivot(index=params, columns="level", values="acc5")
    results["zero"] = by_level[0]
    results["control_curve"] = by_level[list(DEV_SWEEP[1:])].mean(axis=1)
    reference = results.loc[(-1., -1., -1.)]
    guard = ((results[TIERS[0]] >= reference[TIERS[0]] - .01)
             & (results[TIERS[1]] >= reference[TIERS[1]] - .01)
             & (results[TIERS[2]] >= reference[TIERS[2]])
             & (results.clear_endpoint_px <= reference.clear_endpoint_px)
             & (results.zero >= reference.zero - .01))
    results["eligible"] = guard
    results["score"] = (results[TIERS[2]] + results.control_curve) / 2
    # Treat differences under 0.1 percentage points as practically tied.
    results["near_best"] = guard & (results.score >= results.loc[guard, "score"].max() - .001)
    return results.reset_index().sort_values(["near_best", "max_offset", "score"],
                                            ascending=[False, True, False], ignore_index=True)


def main():
    args, samples = arguments("e2", "dev")
    candidate = read_config(args.params or PERSPECTIVE_PARAMS)
    base = select_base_frames([sample for sample in samples if sample.visibility == SCREENED])
    if not base:
        raise ValueError("Pair verification needs supported DEV frames for the controlled check.")
    rows = []
    for sample in samples:
        rows.extend(measure(sample, sample.read_image(), sample.truth, candidate))
    for sample in base:
        image = sample.read_image()
        for level in DEV_SWEEP:
            warped, truth = impose_bend(image, sample.truth, level)
            rows.extend(measure(sample, warped, truth, candidate, level))
    frame = pd.DataFrame(rows)
    frame.to_csv(args.output_dir / "per_image.csv", index=False)
    summarize(frame[frame.level < 0], [*GRID, "tier", "method"]).to_csv(args.output_dir / "summary.csv", index=False)
    summarize(frame[frame.level >= 0], [*GRID, "level", "method"]).to_csv(
        args.output_dir / "controlled_summary.csv", index=False)
    ranked = rank(frame)
    ranked.to_csv(args.output_dir / "ranking.csv", index=False)
    selected = ranked.iloc[0]
    if selected.max_offset < 0:
        raise RuntimeError("The previous P is the strongest candidate satisfying the DEV guard.")
    config = replace(candidate, verify_pair=True, verification_margin=float(selected.margin),
                     verification_near_gain=float(selected.near_gain), verification_max_offset=float(selected.max_offset))
    payload = dict(split="dev", dev_images=len(samples), controlled_clips=len(base), controlled_levels=DEV_SWEEP,
                   guard_satisfied=bool(selected.eligible), parameters=asdict(config))
    (args.output_dir / "selected_params.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(ranked.head(5).round(4).to_string(index=False), flush=True)
    print(config, flush=True)


if __name__ == "__main__":
    main()
