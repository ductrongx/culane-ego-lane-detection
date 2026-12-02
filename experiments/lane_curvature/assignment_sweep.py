"""E2 for the course assignment. Use only DEV images and DEV-derived controls."""

from dataclasses import asdict, replace
import json
from pathlib import Path

import numpy as np
import pandas as pd

from assignment_controls import impose_bend, select_base_frames
from shared import COLORS, draw_comparison, draw_frame, draw_lanes, observe_sample, plt, save_plot, score
from lane_curvature import b0, proposed
from lane_curvature.data import TIERS
from lane_curvature.directional_evidence import tangent_field
from lane_curvature.features import NEAR_ROWS, ROWS, SEARCH_ROWS, SIZE, WIDE_ROWS, observe
from lane_curvature.stripe_evidence import stripe_centers


BASELINE_FACTORS = {"ridge_scale": (.75, 1., 1.5), "huber_px": (1.5, 3., 6.)}
PROPOSED_FACTORS = {"curve_limit": (16, 24, 32), "pair_weight": (.12, .24, .36),
                    "stripe_mix": (0., .5, 1.), "direction_weight": (0., .2, .4),
                    "far_margin": (.1, .2, .4)}
CONTROL_BEND = 16


def choose_images(samples):
    groups = []
    rng = np.random.default_rng(813)
    for tier, size in zip(TIERS, (12, 12, 8)):
        pool = sorted((s for s in samples if s.tier == tier), key=lambda s: s.source)
        shuffled = [pool[i] for i in rng.permutation(len(pool))]
        clips = {s.clip: s for s in reversed(shuffled)}
        unique = list(reversed(clips.values()))
        selected = {s.source for s in unique}
        groups.append((unique + [s for s in shuffled if s.source not in selected])[:size])
    if any(not group for group in groups):
        raise ValueError("E2 needs all three DEV tiers.")
    return [sample for group in groups for sample in group]


def parameter_runs(sample, image, truth, scope, seed):
    observed = observe_sample(sample, image)
    results = {seed: proposed(observed, seed).x}
    if scope == "real":
        for factor, values in BASELINE_FACTORS.items():
            for value in values:
                predictions = (b0(observe(image, ridge_scale=value, full_roi=sample.row_transform is not None))
                               if factor == "ridge_scale" else b0(observed, huber_px=value))
                yield score(sample, "B0", predictions, truth=truth, scope=scope, factor=factor, value=value)
    for factor, values in PROPOSED_FACTORS.items():
        for value in values:
            config = replace(seed, **{factor: value})
            if config not in results:
                results[config] = proposed(observed, config).x
            yield score(sample, "P", results[config], truth=truth, scope=scope, factor=factor, value=value)


def run_e2(samples, seed, output):
    chosen = choose_images(samples)
    controls = select_base_frames(samples)[:8]
    if not controls:
        raise ValueError("E2 needs DEV source images with support on both lane boundaries.")
    records = []
    for i, sample in enumerate(chosen, 1):
        records.extend(parameter_runs(sample, sample.read_image(), sample.truth, "real", seed))
        if i % 8 == 0:
            print(f"E2 DEV {i}/{len(chosen)}", flush=True)
    for sample in controls:
        image, label = impose_bend(sample.read_image(), sample.truth, CONTROL_BEND)
        records.extend(parameter_runs(sample, image, label, "controlled", seed))
    frame = pd.DataFrame(records)
    frame.to_csv(output / "per_image.csv", index=False)
    grouped = frame.groupby(["method", "factor", "value", "scope", "tier"], observed=True)
    summary = grouped.agg(images=("source", "size"), acc5=("acc5", "mean"),
                          endpoint_px=("endpoint_cap50", "mean")).reset_index()
    summary.to_csv(output / "summary.csv", index=False)
    cap = summary[summary.factor == "curve_limit"]
    rank = cap[cap.scope == "real"].pivot(index="value", columns="tier", values="acc5")
    rank["controlled_16"] = cap[cap.scope == "controlled"].set_index("value").acc5
    rank["score"] = rank[[TIERS[1], TIERS[2], "controlled_16"]].mean(axis=1)
    rank["near_guard"] = rank[TIERS[0]] >= rank.loc[seed.curve_limit, TIERS[0]] - .02
    rank = rank.reset_index().sort_values(["near_guard", "score", "value"], ascending=[False, False, True])
    rank.to_csv(output / "ranking.csv", index=False)
    config = replace(seed, curve_limit=int(rank.iloc[0].value))
    payload = dict(split="dev", dev_images=len(chosen), dev_pool=len(samples),
                   controlled_clips=len(controls), controlled_added_sagitta_px=CONTROL_BEND,
                   selected_factor="curve_limit", parameters=asdict(config))
    (output / "selected_params.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    plot_sweeps(chosen, frame, summary, seed, output)
    plot_stages(example_for(chosen, TIERS[2]), config, output / "pipeline_stages.png")
    print(rank.round(4).to_string(index=False), flush=True)


def example_for(samples, tier):
    eligible = sorted((s for s in samples if s.tier == tier), key=lambda s: (s.sagitta, s.source))
    return eligible[len(eligible) // 2]


def plot_sweeps(samples, frame, summary, seed, output):
    by_source = {sample.source: sample for sample in samples}
    factors = list(BASELINE_FACTORS.items()) + list(PROPOSED_FACTORS.items())
    figure, axes = plt.subplots(len(factors), 3, figsize=(13, 1.65 * len(factors)), layout="constrained")
    for panels, (factor, values) in zip(axes, factors):
        baseline = factor in BASELINE_FACTORS
        tier = TIERS[0] if baseline else TIERS[2]
        real = frame[(frame.scope == "real") & (frame.factor == factor)]
        spread = real.groupby("source").acc5.agg(lambda x: x.max() - x.min())
        tiers = real.drop_duplicates("source").set_index("source").tier
        preferred = spread[tiers == tier]
        sample = by_source[(preferred if preferred.max() > 0 else spread).idxmax()]
        image = sample.read_image()
        original = observe_sample(sample, image)
        for axis, value in zip(panels, values):
            if baseline:
                observed = (observe(image, ridge_scale=value, full_roi=sample.row_transform is not None)
                            if factor == "ridge_scale" else original)
                prediction = b0(observed, huber_px=value if factor == "huber_px" else 3.)
            else:
                prediction = proposed(original, replace(seed, **{factor: value})).x
            method = "B0" if baseline else "P"
            acc = score(sample, method, prediction)["acc5"]
            mean = summary.loc[(summary.factor == factor) & (summary.value == value)
                               & (summary.scope == "real") & (summary.tier == sample.tier), "acc5"].iloc[0]
            draw_comparison(axis, image, sample.truth, prediction, method,
                            f"{method} | {factor} = {value:g}\nExample {acc:.1%} | DEV tier {mean:.1%}")
    figure.suptitle("E2 | Examples selected to show parameter sensitivity | Same DEV image within each row")
    save_plot(figure, output / "parameter_images.png")


def plot_stages(sample, config, path):
    image = sample.read_image()
    observed = observe_sample(sample, image)
    picked = proposed(observed, config)
    baseline = b0(observed)
    centers = stripe_centers(image)
    tangent = tangent_field(image)
    figure, axes = plt.subplots(2, 4, figsize=(15, 5.1), layout="constrained")
    panels = axes.ravel()
    draw_frame(panels[0], image, f"1. Shared image | {sample.image.stem}")
    draw_lanes(panels[0], sample.truth, COLORS["truth"], linestyle="--")
    evidence_rows = np.r_[WIDE_ROWS, NEAR_ROWS]
    fields = ((observed.ridge, ROWS, "2. Bright ridge response"),
              (centers, evidence_rows, "4. Paint-center response"),
              (np.linalg.norm(tangent, axis=0), evidence_rows, "5. Gradient direction coherence"))
    for panel, (field, rows, title) in zip(panels[[1, 3, 4]], fields):
        panel.imshow(field, cmap="magma", aspect="auto", interpolation="nearest",
                     extent=(0, SIZE[0] - 1, rows[-1], rows[0]))
        panel.set_title(title)
        panel.set_xticks([])
        panel.set_yticks([])
    draw_frame(panels[2], image, "3. B0 guides and selected points")
    for guide, lane in zip(observed.guides, observed.points):
        panels[2].plot(guide, ROWS, color="#ff9634", linewidth=1.1)
        panels[2].scatter(lane.x, ROWS[lane.rows], color="#ffe477", s=10)
    draw_frame(panels[5], image, "6. P coarse lane-pair hypothesis")
    draw_lanes(panels[5], picked.coarse, COLORS["P"])
    draw_comparison(panels[6], image, sample.truth, baseline, "B0", "7. B0 robust line fit")
    draw_comparison(panels[7], image, sample.truth, picked.x, "P", "8. P final pair")
    figure.suptitle("E2 | Intermediate pipeline outputs on one DEV image")
    save_plot(figure, path)
