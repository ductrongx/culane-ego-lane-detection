"""Final EVAL table for the Linh selector, using parameters locked on DEV.

Reports the full 400-frame EVAL split and the 357-frame clean subset
(visibility screen passed, mean brightness > 90).  All methods see the same
frames and the same 22-row annotation.
"""

from __future__ import annotations

import json

import pandas as pd

from shared import (PALETTE, TIERS, arguments, draw_frame, draw_lanes,
                    image_brightness, plt, read_locked, save_plot, save_rows, score, summarize)
from ha.baseline import hough_baseline
from ha.proposed import hyperbola_ransac
from hao_lane_detection.proposed import create_v02, predict as hao_predict
from lane_curvature.baselines import b0, b1
from lane_curvature.data import SCREENED
from lane_curvature.features import observe
from lane_curvature.proposed import proposed
from linh_.method import select

METHODS = ("B0", "B1", "P", "HA_hough", "HA_hyperbola", "Hao_v02", "Linh")
MAIN = ("B0", "P", "HA_hyperbola", "Linh")


def main() -> None:
    args, samples = arguments("final_eval", "eval")
    selector, p_config, ha_config = read_locked(args.params)
    hao = create_v02()
    rows = []
    examples = {}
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
            "P": p,
            "HA_hough": hough_baseline(image),
            "HA_hyperbola": ha,
            "Hao_v02": hao_predict(hao.observe(image)),
            "Linh": select(observed, image, p=p, ha=ha, b1_curve=b1_curve, config=selector)[0],
        }
        for method, curve in curves.items():
            rows.append(score(sample, method, curve, brightness=brightness))
        if sample.tier == "clear_curve" and "clear" not in examples:
            examples["clear"] = (sample, image, curves)
        if index % 50 == 0:
            print(f"{index}/{len(samples)}", flush=True)

    frame = save_rows(rows, args.output_dir)
    full_summary = summarize(frame, ["method"])
    full_summary.to_csv(args.output_dir / "summary.csv", index=False)
    by_tier = summarize(frame, ["tier", "method"])
    by_tier.to_csv(args.output_dir / "by_tier.csv", index=False)
    print(full_summary.round(4).to_string(index=False), flush=True)
    print(by_tier.round(4).to_string(index=False), flush=True)

    clean = frame[(frame.visibility == SCREENED) & (frame.brightness > 90)]
    clean_summary = summarize(clean, ["method"])
    clean_summary.to_csv(args.output_dir / "clean_summary.csv", index=False)
    clean_tier = summarize(clean, ["tier", "method"])
    clean_tier.to_csv(args.output_dir / "clean_by_tier.csv", index=False)
    print(f"clean subset: {clean.source.nunique()} images", flush=True)

    delta = tier_delta(by_tier)
    delta.to_csv(args.output_dir / "delta_vs_b0_pp.csv", index=False)
    payload = {
        "split": "eval",
        "frames": int(frame.source.nunique()),
        "clean_frames": int(clean.source.nunique()),
        "by_tier_counts": {tier: int(frame[frame.tier == tier].source.nunique()) for tier in TIERS},
        "clean_tier_counts": {tier: int(clean[clean.tier == tier].source.nunique()) for tier in TIERS},
        "locked_params": str(args.params) if args.params else "defaults",
        "summary": full_summary.round(6).to_dict(orient="records"),
        "clean_summary": clean_summary.round(6).to_dict(orient="records"),
        "by_tier": by_tier.round(6).to_dict(orient="records"),
        "clean_by_tier": clean_tier.round(6).to_dict(orient="records"),
        "delta_vs_b0_pp": delta.round(4).to_dict(orient="records"),
    }
    (args.output_dir / "final_summary.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    plot_examples(examples, args.output_dir)


def tier_delta(by_tier: pd.DataFrame) -> pd.DataFrame:
    table = by_tier.pivot(index="tier", columns="method", values="acc5").reindex(TIERS)
    rows = []
    for tier in TIERS:
        for method in MAIN:
            rows.append({"tier": tier, "method": method,
                         "acc5": float(table.loc[tier, method]),
                         "delta_vs_b0_pp": float((table.loc[tier, method] - table.loc[tier, "B0"]) * 100)})
    return pd.DataFrame(rows)


def plot_examples(examples: dict, output_dir) -> None:
    sample, image, curves = examples["clear"]
    figure, axes = plt.subplots(1, 3, figsize=(16, 3.8), layout="constrained")
    draw_frame(axes[0], image, f"EVAL clear curve | sagitta {sample.sagitta:.2f} px")
    draw_lanes(axes[0], sample.truth, PALETTE["truth"], linestyle="--", width=1.5, label="ground truth")
    axes[0].legend(loc="lower left", fontsize=7, frameon=False)
    for axis, method in zip(axes[1:], ("B0", "Linh")):
        measured = score(sample, method, curves[method])
        draw_frame(axis, image, f"{method} | Acc@5 {measured['acc5']:.0%} | "
                                f"endpoint {measured['endpoint_cap50']:.0f} px")
        draw_lanes(axis, sample.truth, PALETTE["truth"], linestyle="--", width=1.4)
        draw_lanes(axis, curves[method], PALETTE[method], width=1.6)
    figure.suptitle(f"Final EVAL example: {sample.source}")
    save_plot(figure, output_dir / "comparison.png")


if __name__ == "__main__":
    main()
