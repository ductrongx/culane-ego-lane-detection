"""E3: remove one part of P at a time on the same EVAL photos."""

from dataclasses import replace

from shared import TIERS, arguments, plt, read_config, save_plot, save_stratified, score
from lane_curvature import observe
from lane_curvature.proposed import candidates, select


def main():
    args, samples = arguments("e3", "eval")
    config = read_config(args.params)
    rows = []
    for sample in samples:
        fits = candidates(observe(sample.read_image()), couplings=(config.coupling,))
        for method, fit in (("B0", "line"), ("B1", "independent")):
            rows.append(score(sample, method, fits[fit].x, selected_model=fit))
        choices = {
            "P": select(fits, config),
            "P_no_gate": select(fits, config, gate=False),
            "P_no_coupling": select(fits, replace(config, coupling=0.)),
            "P_no_curves": select(fits, config, curves=False),
        }
        for method, chosen in choices.items():
            rows.append(score(sample, method, chosen.x, selected_model=chosen.model))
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
