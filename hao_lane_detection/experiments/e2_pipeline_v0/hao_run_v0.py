"""E2 – chạy pipeline của Hạo v0: dò tham số trên DEV (B0), khoá, rồi chấm EVAL một lần với B0 / B1 / P.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/e2_pipeline_v0/hao_run_v0.py [--limit N]
Vẽ lại hình: thêm --plot-only
Kết quả: results/b0_duc_v0_oracle.png, results/dev_grid.csv, results/locked_params.json, results/eval_summary.csv, results/eval_per_image.csv
"""
import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
for path in ("src", "experiments/lane_curvature", "hao_lane_detection"):
    sys.path.insert(0, str(REPO / path))
from lane_curvature.baselines import b0  # noqa: E402
from lane_curvature.data import TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.metrics import lane_metrics  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare, score  # noqa: E402  (file của Đức, chỉ import)
from hao_pipeline import HaoLaneDetectorV0, LanePriors  # noqa: E402

HERE = Path(__file__).resolve().parent
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
GRID = {"alpha": (0.25, 0.5, 1.0, 2.0), "link_tol": (5.0, 8.0, 12.0), "max_gap": (3, 6)}
ROW_270 = int(np.flatnonzero(ROWS == 270)[0])


def observations_from_ridge(detector, image, ridge):
    """Như HaoLaneDetectorV0.observe nhưng dùng ridge đã tính sẵn (để dò tham số nhanh)."""
    pair = detector.choose_pair(detector.build_strands(ridge))
    if pair is None:
        return observe(image), True
    guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
    return Observations(ridge, guides, tuple(s.to_lane_points() for s in pair)), False


def tune_on_dev(priors, limit):
    """Dò GRID trên DEV bằng B0 Acc@5 trung bình 3 tầng; trả (bảng kết quả, cấu hình tốt nhất)."""
    samples = load_samples(MANIFEST, "dev", limit=limit)
    cache = [(s, s.read_image()) for s in samples]
    cache = [(s, image, ridge_response(image)) for s, image in cache]
    rows = []
    for alpha, link_tol, max_gap in itertools.product(*GRID.values()):
        detector = HaoLaneDetectorV0(priors, alpha=alpha, link_tol=link_tol, max_gap=max_gap)
        accs = {t: [] for t in TIERS}
        fallbacks = 0
        for s, image, ridge in cache:
            obs, fell_back = observations_from_ridge(detector, image, ridge)
            fallbacks += fell_back
            accs[s.tier].append(lane_metrics(s.truth, b0(obs))["acc5"])
        tier_means = {t: 100 * np.mean(v) for t, v in accs.items()}
        rows.append(dict(alpha=alpha, link_tol=link_tol, max_gap=max_gap, **tier_means,
                         mean3=np.mean(list(tier_means.values())), fallback_pct=100 * fallbacks / len(cache)))
        print(rows[-1], flush=True)
    grid = pd.DataFrame(rows).sort_values("mean3", ascending=False)
    best = grid.iloc[0]
    return grid, dict(alpha=float(best.alpha), link_tol=float(best.link_tol), max_gap=int(best.max_gap))


def evaluate(priors, params, limit):
    """Chấm EVAL một lần: B0 / B1 / P của Đức trên Observations của v0; thêm cột guide_err (|x_dẫn − x_nhãn| ở y = 270)."""
    detector = HaoLaneDetectorV0(priors, **params)
    rows = []
    for s in load_samples(MANIFEST, "eval", limit=limit):
        image = s.read_image()
        obs = detector.observe(image)
        methods, _ = compare(obs, PConfig())
        guide_err = np.abs(obs.guides[:, ROW_270] - s.truth[:, ROW_270])
        for method, prediction in methods.items():
            rows.append(score(s, method, prediction, pipeline="hao_v0", fallback=detector.fallback,
                              guide_wrong=float(np.mean(guide_err > 13))))
    frame = pd.DataFrame(rows)
    summary = frame.pivot_table(index="method", columns="tier", values="acc5", aggfunc="mean")[list(TIERS)] * 100
    summary["tất_cả"] = frame.groupby("method").acc5.mean() * 100
    summary["D_%biên_lệch>13px"] = frame[frame.method == "B0"].groupby("tier").guide_wrong.mean().reindex(list(TIERS)).mean() * 100
    return frame, summary.round(2)


def bar_figure(path):
    """Cột B0 Acc@5 theo tầng: Đức (E1 image) / v0 / oracle_line (E1) -> results/b0_duc_v0_oracle.png."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    e1 = pd.read_csv(REPO / "hao_lane_detection/experiments/e1_oracle_guide/results/per_image.csv")
    e1 = e1[e1.method == "B0"].groupby(["guide", "tier"]).acc5.mean() * 100
    v0 = pd.read_csv(HERE / "results/eval_per_image.csv")
    v0 = v0[v0.method == "B0"].groupby("tier").acc5.mean() * 100
    series = {"Đức": e1["image"], "Hạo v0": v0, "chỉ đúng vạch (trần E1)": e1["oracle_line"]}
    colors = ["#9e9e9e", "#fb8c00", "#1e88e5"]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for k, ((name, values), color) in enumerate(zip(series.items(), colors)):
        xs = np.arange(3) + (k - 1) * 0.27
        ys = [values[t] for t in TIERS]
        ax.bar(xs, ys, 0.27, color=color, label=name)
        for x, y in zip(xs, ys):
            ax.text(x, y + 1, f"{y:.1f}", ha="center", fontsize=8)
    ax.set_xticks(range(3), ["gần thẳng", "cong nhẹ", "cong rõ"])
    ax.set_ylabel("B0 Acc@5 (%) — EVAL 400 ảnh")
    ax.set_ylim(0, 90)
    ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)



def main():
    """DEV: kỳ vọng + dò tham số -> khoá -> EVAL."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--plot-only", action="store_true", help="chỉ vẽ lại hình từ kết quả đã lưu")
    args = parser.parse_args()
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    if args.plot_only:
        bar_figure(out / "b0_duc_v0_oracle.png")
        return
    priors = LanePriors.from_samples(load_samples(MANIFEST, "dev"))
    print("priors", priors)
    grid, params = tune_on_dev(priors, args.limit)
    grid.round(2).to_csv(out / "dev_grid.csv", index=False)
    (out / "locked_params.json").write_text(json.dumps({"split": "dev", "params": params, "priors": priors.__dict__}, indent=2))
    print("locked", params)
    frame, summary = evaluate(priors, params, args.limit)
    frame.to_csv(out / "eval_per_image.csv", index=False)
    summary.to_csv(out / "eval_summary.csv")
    d_by_tier = frame[frame.method == "B0"].groupby("tier").guide_wrong.mean().reindex(list(TIERS)) * 100
    print(summary.drop(columns="D_%biên_lệch>13px").to_string())
    print("D theo tầng (%):", d_by_tier.round(1).to_dict(), "| fallback %:", round(100 * frame.fallback.mean(), 1))
    bar_figure(out / "b0_duc_v0_oracle.png")


if __name__ == "__main__":
    main()
