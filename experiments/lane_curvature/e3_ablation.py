"""E3: remove one part of P at a time on the same EVAL photos."""

from dataclasses import replace

from shared import TIERS, arguments, plt, read_config, save_plot, save_stratified, score
from lane_curvature import b0, b1, observe, proposed
from lane_curvature.proposed import endpoint_p


def main():
    args, samples = arguments("e3", "eval")
    config = read_config(args.params)
    variants = {
        "P": config,
        "P_no_pair_verification": replace(config, verify_pair=False),
        "P_no_fan": replace(config, fan_weight=0.),
        "P_no_broad_curve": replace(config, curve_limit=0),
        "P_no_curve_gate": replace(config, curve_limit=0, bend_limit=config.curve_limit or config.bend_limit,
                                   bend_penalty=config.curve_penalty),
        "P_no_curves": replace(config, curve_limit=0, bend_limit=0),
        "P_no_near_in_search": replace(config, near_weight=0., stripe_near_weight=0.),
    }
    if config.stripe_mix:
        variants = {name: variants[name] for name in ("P", "P_no_curves", "P_no_near_in_search")}
        variants["P_no_stripes"] = replace(config, stripe_mix=0., direction_weight=0.)
    if config.direction_weight:
        variants["P_no_direction"] = replace(config, direction_weight=0.)
    if config.far_join:
        variants["P_no_far"] = replace(config, far_join=0)
        for name in ("P_no_curves", "P_no_stripes"):
            if name in variants:
                variants[name] = replace(variants[name], far_join=0)
    rows = []
    for sample in samples:
        observed = observe(sample.read_image())
        for method, predict in (("B0", b0), ("B1", b1)):
            rows.append(score(sample, method, predict(observed)))
        choices = {method: proposed(observed, variant) for method, variant in variants.items()}
        choices["P_endpoint"] = endpoint_p(observed)
        for method, chosen in choices.items():
            rows.append(score(sample, method, chosen.x, selected_model=chosen.model, bend_px=chosen.bend))
    _, summary = save_stratified(rows, args.output_dir)
    plot_ablation(summary, args.output_dir)


def plot_ablation(summary, output_dir):
    main = summary[summary.scope == "screened"]
    if main.empty:
        main = summary[summary.scope == "all"]
    by_tier = main.pivot(index="tier", columns="method", values="acc5").reindex(TIERS)
    scoring = by_tier.mul(100)
    scoring.subtract(scoring["P"], axis=0).to_csv(output_dir / "delta_from_p_pp.csv")
    figure, axis = plt.subplots(figsize=(9.3, 4.6), layout="constrained")
    scoring.plot(kind="bar", ax=axis, width=.86, rot=0, colormap="tab10")
    axis.set(xlabel="CULane curvature tier", ylabel="Acc@5 (%)", ylim=(0, 100), title="Component ablation on EVAL")
    axis.legend(ncol=3, frameon=False, fontsize=8)
    save_plot(figure, output_dir / "ablation.png")


if __name__ == "__main__":
    main()
