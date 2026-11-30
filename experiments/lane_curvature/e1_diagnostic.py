"""E1: diagnose curvature failures on real, stratified EVAL frames."""

from shared import (SCREENED, arguments, compare, draw_comparison, draw_frame, plt,
                    read_config, save_plot, save_stratified, score)
from lane_curvature import observe
from lane_curvature.baselines import fit_reference


def main():
    args, samples = arguments("e1", "eval")
    config = read_config(args.params)
    rows = []
    for sample in samples:
        image = sample.read_image()
        methods, chosen = compare(observe(image), config)
        methods.update(oracle_B0=fit_reference(sample.truth, 1), oracle_B1=fit_reference(sample.truth, 2))
        for method, prediction in methods.items():
            rows.append(score(sample, method, prediction,
                              selected_model=chosen.model if method == "P" else ""))
    frame, _ = save_stratified(rows, args.output_dir)
    diagnostic_gallery(samples, frame, args.output_dir, config)
    geometry_plot(frame, args.output_dir)


def diagnostic_gallery(samples, frame, output_dir, config):
    sample_by_id = {sample.source: sample for sample in samples}
    values = frame.pivot(index="source", columns="method", values="acc5")
    oracle = frame[frame.method == "oracle_B0"].set_index("source")
    values["oracle_endpoint"] = oracle.endpoint_cap50
    values["sagitta_px"] = oracle.sagitta_px
    values["screened"] = oracle.visibility == SCREENED
    values["geometric_signature"] = ((values.oracle_endpoint > 5) & (values.oracle_B1 > values.oracle_B0))
    failures = values[values.B0 < .75].sort_values(
        ["screened", "geometric_signature", "sagitta_px", "B0"], ascending=[False, False, False, True])
    examples, clips = [], set()
    for source in failures.index:
        sample = sample_by_id[source]
        if sample.clip not in clips:
            examples.append(sample)
            clips.add(sample.clip)
        if len(examples) == 3:
            break
    if not examples:
        print("No EVAL image had B0 Acc@5 < 75%.")
        return
    values.loc[[sample.source for sample in examples]].to_csv(output_dir / "failure_cases.csv")
    figure, axes = plt.subplots(len(examples), 5, figsize=(16, 1.95 * len(examples)), squeeze=False)
    for panels, sample in zip(axes, examples):
        image = sample.read_image()
        methods, _ = compare(observe(image), config)
        draw_frame(panels[0], image, f"{sample.image.stem} | C={sample.sagitta:.1f} px")
        for axis, (method, prediction) in zip(panels[1:4], methods.items()):
            draw_comparison(axis, image, sample.truth, prediction, method, f"{method} | {values.loc[sample.source, method]:.0%}")
        draw_comparison(panels[4], image, sample.truth, fit_reference(sample.truth, 1), "B0",
                        f"B0 on labels | end error {values.loc[sample.source, 'oracle_endpoint']:.1f} px")
    figure.suptitle("Real CULane failures | dashed cyan = annotation")
    save_plot(figure, output_dir / "failure_cases.png")


def geometry_plot(frame, output_dir):
    oracle = frame[frame.method == "oracle_B0"]
    figure, axis = plt.subplots(figsize=(7.4, 4.5), layout="constrained")
    axis.scatter(oracle.sagitta_px, oracle.endpoint_cap50, color="#16788c", alpha=.53, s=18)
    axis.axhline(5, color="#bf5429", linestyle="--", label="5 px tolerance")
    axis.set(xlabel="Annotated centerline sagitta (px)", ylabel="Maximum endpoint error (px)",
             title="Geometry diagnosis | straight fit directly on annotation points")
    axis.legend(frameon=False)
    save_plot(figure, output_dir / "oracle_geometry.png")


if __name__ == "__main__":
    main()
