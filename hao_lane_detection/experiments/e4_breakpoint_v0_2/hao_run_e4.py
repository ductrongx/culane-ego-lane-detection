"""E4 – điểm gãy của v0.2: (1) phép bẻ của Đức Δx = d(t²−1), (2) phép bẻ phối cảnh Δx = A/(y − y_h), (3) ảnh thật theo sagitta.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/e4_breakpoint_v0_2/hao_run_e4.py [--clips N] [--only old|perspective]
Kết quả: results/controlled_per_image.csv, results/controlled_summary.csv, results/breakpoints.json,
         results/real_summary.csv, results/sweep.png, results/example.png
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
for path in ("src", "experiments/lane_curvature", "hao_lane_detection", "hao_lane_detection/experiments/v0_1_curvature"):
    sys.path.insert(0, str(REPO / path))
from e4_breakpoint import impose_bend  # noqa: E402  (file của Đức, chỉ import)
from lane_curvature.data import SCREENED, load_samples  # noqa: E402
from lane_curvature.features import ROWS, SIZE, T, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare  # noqa: E402  (file của Đức, chỉ import)
from hao_pipeline import HaoLaneDetectorV0, HaoLaneDetectorV01, tangent_extension  # noqa: E402
from hao_run_v0_1 import load_v0  # noqa: E402

HERE = Path(__file__).resolve().parent
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
V01_PER_IMAGE = REPO / "hao_lane_detection/experiments/v0_1_curvature/results/per_image.csv"
LEVELS = (0, 4, 8, 12, 16, 20, 24, 32, 40, 48)
REAL_EDGES = (0, 1.5, 3.5, 5, 8, 12, 20, np.inf)
DROP = 10.0  # gãy = tụt ≥ 10 điểm so với d = 0, ở 2 mức liên tiếp
SERIES = [("duc", "P"), ("v0", "P"), ("v0.2", "P"), ("v0.2", "P_tan")]


def select_base(samples, n_clips):
    """Ảnh gốc: EVAL gần thẳng qua sàng lọc, mỗi clip 1 ảnh, ưu tiên vạch rõ (min_paint lớn) – quy tắc của Đức."""
    chosen = {}
    for s in sorted((s for s in samples if s.tier == "near_straight" and s.visibility == SCREENED),
                    key=lambda s: (-s.min_paint, s.source)):
        chosen.setdefault(s.clip, s)
        if len(chosen) == n_clips:
            break
    return list(chosen.values())


def run_hao(detector, image):
    """②③ của Hạo + ④ của Đức; trả (dict phương pháp -> đường, có rơi về Đức không)."""
    ridge = ridge_response(image)
    pair = detector.choose_pair(detector.build_strands(ridge))
    if pair is None:
        obs, fell_back = observe(image), True
    else:
        guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
        obs, fell_back = Observations(ridge, guides, tuple(s.to_lane_points() for s in pair)), False
    methods, _ = compare(obs, PConfig())
    return {"P": methods["P"], "P_tan": tangent_extension(methods["P"])}, fell_back


def score_curves(truth, curves):
    """Acc@5 toàn bộ 44 điểm và riêng 20 điểm ở y > 270."""
    ok = np.isfinite(curves) & (np.abs(curves - truth) <= 5)
    return ok.mean(), ok[:, ROWS > 270].mean()


def controlled(base, detectors):
    """Mỗi ảnh gốc × mỗi mức d: bẻ cong ảnh + nhãn, chạy 4 chuỗi, ghi Acc@5 và tỉ lệ rơi về Đức."""
    rows = []
    for i, s in enumerate(base):
        image = s.read_image()
        for d in LEVELS:
            warped, truth = impose_bend(image, s.truth, d)
            duc = compare(observe(warped), PConfig())[0]["P"]
            outputs = {("duc", "P"): (duc, False)}
            for name, detector in detectors.items():
                curves, fell_back = run_hao(detector, warped)
                for method, c in curves.items():
                    outputs[(name, method)] = (c, fell_back)
            for (name, method), (c, fell_back) in outputs.items():
                acc, acc_below = score_curves(truth, c)
                rows.append(dict(source=s.source, clip=s.clip, d=d, pipeline=name, method=method,
                                 acc5=acc, acc5_below270=acc_below, fallback=fell_back))
        print(f"\r{i + 1}/{len(base)}", end="", flush=True)
    print()
    return pd.DataFrame(rows)


def mean_ci(values, n_boot=2000, seed=0):
    """Trung bình và KTC 95% bootstrap (mỗi ảnh một clip khác nhau nên lấy lại theo ảnh)."""
    values = np.asarray(values)
    boot = np.random.default_rng(seed).choice(values, (n_boot, len(values))).mean(1)
    return values.mean(), np.percentile(boot, 2.5), np.percentile(boot, 97.5)


def summarize_controlled(frame):
    """Acc@5 (%) theo (chuỗi, d) kèm KTC, Acc@5 vùng y > 270 và % rơi về Đức."""
    rows = []
    for (name, method, d), part in frame.groupby(["pipeline", "method", "d"]):
        m, lo, hi = mean_ci(part.acc5)
        rows.append(dict(pipeline=name, method=method, d=d, acc5=100 * m, ci_low=100 * lo, ci_high=100 * hi,
                         acc5_below270=100 * part.acc5_below270.mean(), fallback_pct=100 * part.fallback.mean()))
    return pd.DataFrame(rows)


def breakpoint_of(summary, name, method):
    """Mức d đầu tiên tụt ≥ DROP điểm so với d = 0 ở mức đó và mức kế tiếp; kèm mốc 75% tuyệt đối như Đức."""
    part = summary[(summary.pipeline == name) & (summary.method == method)].sort_values("d")
    acc, levels = part.acc5.to_numpy(), part.d.to_numpy()
    low = acc <= acc[0] - DROP
    relative = next((float(levels[i]) for i in range(len(levels) - 1) if low[i] and low[i + 1]), None)
    absolute = next((float(levels[i]) for i in range(len(levels) - 1) if acc[i] < 75 and acc[i + 1] < 75), None)
    return dict(acc_at_0=round(float(acc[0]), 2), break_drop10=relative, break_below75=absolute)


def real_strata():
    """Ảnh thật EVAL: Acc@5 theo khoảng sagitta cho 4 chuỗi (dùng per_image của v0.1: '+b_pair_terms' = v0.2)."""
    frame = pd.read_csv(V01_PER_IMAGE)
    rename = {("duc", "P"): ("duc", "P"), ("v0", "P"): ("v0", "P"),
              ("+b_pair_terms", "P"): ("v0.2", "P"), ("+b_pair_terms", "P_tan"): ("v0.2", "P_tan")}
    frame = frame[[(v, m) in rename for v, m in zip(frame.variant, frame.method)]].copy()
    frame[["pipeline", "method"]] = [rename[(v, m)] for v, m in zip(frame.variant, frame.method)]
    sagitta = {s.source: s.sagitta for s in load_samples(MANIFEST, "eval")}
    frame["sagitta"] = frame.source.map(sagitta)
    frame["range_px"] = pd.cut(frame.sagitta, REAL_EDGES, right=False).astype(str)
    table = frame.groupby(["range_px", "pipeline", "method"], sort=False).agg(
        images=("source", "nunique"), clips=("clip", "nunique"), acc5=("acc5", "mean")).reset_index()
    table["acc5"] *= 100
    table["left_edge"] = table.range_px.str.extract(r"\[([0-9.]+)", expand=False).astype(float)
    return table.sort_values(["left_edge", "pipeline", "method"]).drop(columns="left_edge").reset_index(drop=True)


def plot(summary, real, path):
    """Hai ô: Acc@5 theo d (bẻ cong) có KTC; Acc@5 theo khoảng sagitta thật."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {("duc", "P"): "#757575", ("v0", "P"): "#fb8c00", ("v0.2", "P"): "#1e88e5", ("v0.2", "P_tan"): "#43a047"}
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.2))
    for key, color in colors.items():
        part = summary[(summary.pipeline == key[0]) & (summary.method == key[1])].sort_values("d")
        ax1.plot(part.d, part.acc5, "o-", color=color, label=" ".join(key))
        ax1.fill_between(part.d, part.ci_low, part.ci_high, color=color, alpha=0.12)
        r = real[(real.pipeline == key[0]) & (real.method == key[1])]
        ax2.plot(range(len(r)), r.acc5, "o-", color=color, label=" ".join(key))
    r0 = real[(real.pipeline == "duc")]
    ax2.set_xticks(range(len(r0)), [f"{a}\n({c} clip)" for a, c in zip(r0.range_px, r0.clips)], fontsize=7)
    ax1.set(xlabel="d: độ cong thêm vào (px)", ylabel="Acc@5 (%)", title="Bẻ cong có kiểm soát (cùng ảnh gốc)", ylim=(0, 100))
    ax2.set(xlabel="khoảng sagitta thật (px)", ylabel="Acc@5 (%)", title="Ảnh thật EVAL", ylim=(0, 100))
    ax1.axhline(75, color="gray", ls="--", lw=0.8)
    ax1.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_example(sample, detector, path):
    """Một ảnh gốc ở d = 0, 12, 32: v0.2 P (xanh dương) và P_tan (xanh lá), nhãn trắng đứt."""
    import cv2
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.6))
    for ax, d in zip(axes, (0, 12, 32)):
        warped, truth = impose_bend(sample.read_image(), sample.truth, d)
        curves, _ = run_hao(detector, warped)
        ax.imshow(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))
        for lane in truth:
            ax.plot(lane, ROWS, "w--", lw=1.3)
        for (method, color) in (("P", "#1e88e5"), ("P_tan", "#43a047")):
            for lane in curves[method]:
                ax.plot(lane, ROWS, color=color, lw=2)
        a_p, _ = score_curves(truth, curves["P"])
        a_t, _ = score_curves(truth, curves["P_tan"])
        ax.set(xlim=(0, 639), ylim=(345, 150), title=f"d = {d}: P {a_p:.0%} | P_tan {a_t:.0%}")
        ax.axhline(270, color="white", lw=0.6)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def run_old(args):
    """E4: phép bẻ của Đức d(t²−1) + ảnh thật -> bảng, điểm gãy, hình."""
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    priors, params = load_v0()
    base_kwargs = dict(alpha=params["alpha"], max_gap=params["max_gap"], link_tol=params["link_tol"])
    detectors = {"v0": HaoLaneDetectorV0(priors, **base_kwargs),
                 "v0.2": HaoLaneDetectorV01(priors, **base_kwargs, curve_link=False, term_weights=(1.0, 1.0, 0.0))}
    base = select_base(load_samples(MANIFEST, "eval"), args.clips)
    print("ảnh gốc:", len(base))
    frame = controlled(base, detectors)
    frame = frame[~((frame.pipeline == "v0") & (frame.method == "P_tan"))]
    frame.to_csv(out / "controlled_per_image.csv", index=False)
    summary = summarize_controlled(frame)
    summary.round(2).to_csv(out / "controlled_summary.csv", index=False)
    print(summary.round(1).pivot_table(index="d", columns=["pipeline", "method"], values="acc5").to_string())
    print("vùng y > 270:\n", summary.round(1).pivot_table(index="d", columns=["pipeline", "method"], values="acc5_below270").to_string())
    print("% rơi về Đức:\n", summary[summary.method == "P"].pivot_table(index="d", columns="pipeline", values="fallback_pct").round(1).to_string())
    breaks = {" ".join(k): breakpoint_of(summary, *k) for k in SERIES}
    (out / "breakpoints.json").write_text(json.dumps(dict(base_images=len(base), levels=LEVELS, rule=f"drop>={DROP}", **breaks), indent=2))
    print(json.dumps(breaks, indent=2))
    real = real_strata()
    real.round(2).to_csv(out / "real_summary.csv", index=False)
    print(real.round(1).pivot_table(index="range_px", columns=["pipeline", "method"], values="acc5", sort=False).to_string())
    print(real[real.pipeline == "duc"][["range_px", "images", "clips"]].to_string(index=False))
    plot(summary, real, out / "sweep.png")
    plot_example(base[0], detectors["v0.2"], out / "example.png")


# ---------------- E4b: phép bẻ cong đúng phối cảnh ----------------
PERSPECTIVE_LEVELS = (0, 1, 2, 3.5, 5, 8, 12, 16, 20)


def perspective_profile(y, horizon):
    """Hình dạng độ lệch do khúc cua: g(y) = 1 / (y − y_h); hàng trên 215 giữ bằng g(215) để không nổ gần chân trời."""
    return 1.0 / (np.maximum(y, ROWS[0]) - horizon)


def impose_perspective_bend(image, truth, sagitta, horizon):
    """Dịch mỗi hàng Δx(y) = A·g(y) với A = s / a₁ (a₁ = hệ số bậc 2 của g theo t) -> sagitta tăng đúng s;
    cùng chiều với độ cong sẵn có của nhãn (như impose_bend của Đức). Dịch cả ảnh lẫn nhãn."""
    a1 = np.polyfit(T, perspective_profile(ROWS, horizon), 2)[0]
    existing = np.polyfit(T, truth.mean(axis=0), 2)[0]
    amplitude = (-1 if existing < 0 else 1) * sagitta / a1
    cols, rows = np.meshgrid(np.arange(SIZE[0], dtype=np.float32), np.arange(SIZE[1], dtype=np.float32))
    shift = (amplitude * perspective_profile(rows[:, 0], horizon)).astype(np.float32)
    warped = cv2.remap(image, cols - shift[:, None], rows, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return warped, truth + amplitude * perspective_profile(ROWS, horizon)


def controlled_perspective(base, detectors, horizon):
    """Mỗi ảnh gốc × mỗi mức s: bẻ cong phối cảnh, chạy 4 chuỗi, ghi Acc@5, vùng y > 270, rơi về Đức."""
    rows = []
    for i, s in enumerate(base):
        image = s.read_image()
        for level in PERSPECTIVE_LEVELS:
            warped, truth = impose_perspective_bend(image, s.truth, level, horizon)
            outputs = {("duc", "P"): (compare(observe(warped), PConfig())[0]["P"], False)}
            for name, detector in detectors.items():
                curves, fell_back = run_hao(detector, warped)
                for method, c in curves.items():
                    outputs[(name, method)] = (c, fell_back)
            for (name, method), (c, fell_back) in outputs.items():
                if (name, method) == ("v0", "P_tan"):
                    continue
                acc, acc_below = score_curves(truth, c)
                rows.append(dict(source=s.source, clip=s.clip, d=level, pipeline=name, method=method,
                                 acc5=acc, acc5_below270=acc_below, fallback=fell_back))
        print(f"\r{i + 1}/{len(base)}", end="", flush=True)
    print()
    return pd.DataFrame(rows)


def plot_perspective(summary, real, old, path):
    """Ba ô: phép bẻ cũ của Đức (theo d), phép bẻ phối cảnh (theo s), ảnh thật (theo khoảng sagitta)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {("duc", "P"): "#757575", ("v0", "P"): "#fb8c00", ("v0.2", "P"): "#1e88e5", ("v0.2", "P_tan"): "#43a047"}
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.2))
    for ax, frame, title in ((axes[0], old, "Phép bẻ của Đức: Δx = d(t²−1)"), (axes[1], summary, "Phép bẻ phối cảnh: Δx = A/(y − y_h)")):
        for key, color in colors.items():
            part = frame[(frame.pipeline == key[0]) & (frame.method == key[1])].sort_values("d")
            ax.plot(part.d, part.acc5, "o-", color=color, label=" ".join(key))
            ax.fill_between(part.d, part.ci_low, part.ci_high, color=color, alpha=0.12)
        ax.set(xlabel="sagitta thêm vào (px)", ylabel="Acc@5 (%)", title=title, ylim=(0, 100), xlim=(-1, 50 if frame is old else 21))
        ax.legend(fontsize=8)
    for key, color in colors.items():
        r = real[(real.pipeline == key[0]) & (real.method == key[1])]
        axes[2].plot(range(len(r)), r.acc5, "o-", color=color, label=" ".join(key))
    r0 = real[real.pipeline == "duc"]
    axes[2].set_xticks(range(len(r0)), [f"{a}\n({c} clip)" for a, c in zip(r0.range_px, r0.clips)], fontsize=7)
    axes[2].set(xlabel="sagitta thật (px)", ylabel="Acc@5 (%)", title="Ảnh thật EVAL", ylim=(0, 100))
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_example_perspective(sample, detector, horizon, path):
    """Một ảnh gốc ở s = 0, 5, 12: v0.2 P (xanh dương) và P_tan (xanh lá), nhãn trắng đứt."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.6))
    for ax, level in zip(axes, (0, 5, 12)):
        warped, truth = impose_perspective_bend(sample.read_image(), sample.truth, level, horizon)
        curves, _ = run_hao(detector, warped)
        ax.imshow(cv2.cvtColor(warped, cv2.COLOR_BGR2RGB))
        for lane in truth:
            ax.plot(lane, ROWS, "w--", lw=1.3)
        for method, color in (("P", "#1e88e5"), ("P_tan", "#43a047")):
            for lane in curves[method]:
                ax.plot(lane, ROWS, color=color, lw=2)
        a_p, _ = score_curves(truth, curves["P"])
        a_t, _ = score_curves(truth, curves["P_tan"])
        ax.set(xlim=(0, 639), ylim=(345, 150), title=f"s = {level}: P {a_p:.0%} | P_tan {a_t:.0%}")
        ax.axhline(270, color="white", lw=0.6)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def run_perspective(args):
    """E4b: chạy phép bẻ phối cảnh, so với phép bẻ cũ (đọc controlled_summary.csv) và ảnh thật."""
    out = HERE / "results"
    priors, params = load_v0()
    horizon = priors.vanish_y[0]
    kwargs = dict(alpha=params["alpha"], max_gap=params["max_gap"], link_tol=params["link_tol"])
    detectors = {"v0": HaoLaneDetectorV0(priors, **kwargs),
                 "v0.2": HaoLaneDetectorV01(priors, **kwargs, curve_link=False, term_weights=(1.0, 1.0, 0.0))}
    base = select_base(load_samples(MANIFEST, "eval"), args.clips)
    frame = controlled_perspective(base, detectors, horizon)
    frame.to_csv(out / "perspective_per_image.csv", index=False)
    summary = summarize_controlled(frame)
    summary.round(2).to_csv(out / "perspective_summary.csv", index=False)
    print(summary.round(1).pivot_table(index="d", columns=["pipeline", "method"], values="acc5").to_string())
    print("vùng y > 270:\n", summary.round(1).pivot_table(index="d", columns=["pipeline", "method"], values="acc5_below270").to_string())
    print("% rơi về Đức:\n", summary[summary.method == "P"].pivot_table(index="d", columns="pipeline", values="fallback_pct").round(1).to_string())
    breaks = {" ".join(k): breakpoint_of(summary, *k) for k in SERIES}
    (out / "perspective_breakpoints.json").write_text(json.dumps(dict(base_images=len(base), levels=PERSPECTIVE_LEVELS, horizon=horizon, **breaks), indent=2))
    print(json.dumps(breaks, indent=2))
    old = pd.read_csv(out / "controlled_summary.csv")
    plot_perspective(summary, real_strata(), old, out / "perspective_sweep.png")
    plot_example_perspective(base[0], detectors["v0.2"], horizon, out / "perspective_example.png")


def main():
    """Chạy phép bẻ cũ rồi phép bẻ phối cảnh (phối cảnh cần controlled_summary.csv của phép bẻ cũ)."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--clips", type=int, default=60)
    parser.add_argument("--only", choices=("old", "perspective"), help="chỉ chạy một phép bẻ")
    args = parser.parse_args()
    (HERE / "results").mkdir(exist_ok=True)
    if args.only != "perspective":
        run_old(args)
    if args.only != "old":
        run_perspective(args)


if __name__ == "__main__":
    main()
