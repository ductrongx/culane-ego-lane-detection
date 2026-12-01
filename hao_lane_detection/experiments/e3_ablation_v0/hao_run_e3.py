"""E3 – ablation pipeline v0: tắt từng thành phần, giữ phần còn lại, chấm EVAL theo tầng + bootstrap theo clip.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/e3_ablation_v0/hao_run_e3.py [--limit N]
Kết quả: results/per_image.csv, results/acc5.csv, results/delta_ci.csv, results/ablation.png
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
for path in ("src", "experiments/lane_curvature", "hao_lane_detection"):
    sys.path.insert(0, str(REPO / path))
from lane_curvature.data import TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare, score  # noqa: E402  (file của Đức, chỉ import)
from hao_pipeline import HaoLaneDetectorV0, LanePriors  # noqa: E402

HERE = Path(__file__).resolve().parent
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
LOCKED = REPO / "hao_lane_detection/experiments/e2_pipeline_v0/results/locked_params.json"
E1_PER_IMAGE = REPO / "hao_lane_detection/experiments/e1_oracle_guide/results/per_image.csv"
VARIANTS = {  # tên -> thay đổi so với cấu hình khoá
    "full": {},
    "no_pair": {"term_weights": (0.0, 0.0, 0.0)},
    "no_width": {"term_weights": (0.0, 1.0, 1.0)},
    "no_middle": {"term_weights": (1.0, 0.0, 1.0)},
    "no_vanish": {"term_weights": (1.0, 1.0, 0.0)},
    "no_gap": {"max_gap": 1},
}


def load_locked():
    """Đọc tham số và kỳ vọng đã khoá ở E2 (DEV)."""
    locked = json.loads(LOCKED.read_text())
    priors = LanePriors(**{k: tuple(v) if isinstance(v, list) else v for k, v in locked["priors"].items()})
    return priors, locked["params"]


def observations_of(detector, image, ridge):
    """Observations của v0 từ ridge tính sẵn; không có cặp -> observe của Đức."""
    pair = detector.choose_pair(detector.build_strands(ridge))
    if pair is None:
        return observe(image)
    guides = np.array([np.polyval(s.line(), ROWS) for s in pair])
    return Observations(ridge, guides, tuple(s.to_lane_points() for s in pair))


def run(samples, priors, params):
    """Mỗi ảnh: tính ridge một lần, chạy mọi biến thể, chấm B0 và P."""
    detectors = {name: HaoLaneDetectorV0(priors, **{**params, **change}) for name, change in VARIANTS.items()}
    rows = []
    for i, sample in enumerate(samples):
        image = sample.read_image()
        ridge = ridge_response(image)
        for name, detector in detectors.items():
            methods, _ = compare(observations_of(detector, image, ridge), PConfig())
            for method in ("B0", "P"):
                rows.append(score(sample, method, methods[method], variant=name))
        print(f"\r{i + 1}/{len(samples)}", end="", flush=True)
    print()
    return pd.DataFrame(rows)


def add_duc_baseline(frame):
    """Thêm dòng 'duc' (pipeline Đức, đường dẫn từ ảnh) từ kết quả E1 để so trên cùng ảnh."""
    e1 = pd.read_csv(E1_PER_IMAGE)
    e1 = e1[(e1.guide == "image") & e1.method.isin(["B0", "P"]) & e1.source.isin(frame.source)]
    return pd.concat([frame, e1.drop(columns="guide").assign(variant="duc")], ignore_index=True)


def acc_table(frame):
    """Acc@5 (%) theo (phương pháp, biến thể) × tầng."""
    table = frame.pivot_table(index=["method", "variant"], columns="tier", values="acc5", aggfunc="mean")[list(TIERS)] * 100
    table["tất_cả"] = frame.groupby(["method", "variant"]).acc5.mean() * 100
    return table.round(2)


def bootstrap_delta(frame, method, variant, reference="full", n_boot=2000, seed=0):
    """Chênh lệch Acc@5 (variant − reference) theo tầng, khoảng tin cậy 95% bằng bootstrap lấy mẫu lại theo clip:
    mỗi lần rút ngẫu nhiên có hoàn lại các clip, tính lại trung bình trên ảnh của các clip được rút."""
    rng = np.random.default_rng(seed)
    pivot = frame[frame.method == method].pivot_table(index=["tier", "clip", "source"], columns="variant", values="acc5")
    diff = (pivot[variant] - pivot[reference]).reset_index(name="d")
    rows = []
    for tier in TIERS:
        part = diff[diff.tier == tier]
        by_clip = part.groupby("clip").d.agg(["sum", "count"])
        sums, counts = by_clip["sum"].to_numpy(), by_clip["count"].to_numpy()
        draws = rng.integers(0, len(by_clip), size=(n_boot, len(by_clip)))
        boot = sums[draws].sum(1) / counts[draws].sum(1)
        rows.append(dict(method=method, variant=variant, tier=tier, delta=100 * part.d.mean(),
                         ci_low=100 * np.percentile(boot, 2.5), ci_high=100 * np.percentile(boot, 97.5),
                         clips=len(by_clip)))
    return rows


def plot(delta, path):
    """Cột chênh lệch B0 so với full theo tầng, có thanh sai số 95%."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = delta[delta.method == "B0"]
    variants = [v for v in ["duc", "no_pair", "no_width", "no_middle", "no_vanish", "no_gap"] if v in set(data.variant)]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    colors = ["#757575", "#e53935", "#fb8c00", "#fdd835", "#43a047", "#1e88e5"]
    for k, (variant, color) in enumerate(zip(variants, colors)):
        part = data[data.variant == variant].set_index("tier").reindex(list(TIERS))
        xs = np.arange(3) + (k - (len(variants) - 1) / 2) * 0.14
        ax.bar(xs, part.delta, 0.14, color=color, label=variant,
               yerr=[part.delta - part.ci_low, part.ci_high - part.delta], capsize=2)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xticks(range(3), ["gần thẳng", "cong nhẹ", "cong rõ"])
    ax.set_ylabel("Δ B0 Acc@5 so với v0 đầy đủ (điểm %)")
    ax.legend(fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    """Chạy ablation, ghi bảng và khoảng tin cậy."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    priors, params = load_locked()
    frame = add_duc_baseline(run(load_samples(MANIFEST, "eval", limit=args.limit), priors, params))
    frame.to_csv(out / "per_image.csv", index=False)
    table = acc_table(frame)
    table.to_csv(out / "acc5.csv")
    print(table.to_string())
    delta = pd.DataFrame([row for method in ("B0", "P") for variant in [*VARIANTS, "duc"] if variant != "full"
                          for row in bootstrap_delta(frame, method, variant)]).round(2)
    full = frame[frame.variant == "full"].assign(variant=lambda d: d.method, method="model")
    delta = pd.concat([delta, pd.DataFrame(bootstrap_delta(full, "model", "P", reference="B0")).round(2)])
    delta.to_csv(out / "delta_ci.csv", index=False)
    print(delta.to_string(index=False))
    plot(delta, out / "ablation.png")


if __name__ == "__main__":
    main()
