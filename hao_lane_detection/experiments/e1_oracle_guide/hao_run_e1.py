"""E1 – đường dẫn oracle: giữ nguyên pipeline của Đức, chỉ thay đường dẫn (guide) bằng đường lấy từ nhãn.

Chạy: .venv/bin/python -I hao_lane_detection/experiments/e1_oracle_guide/hao_run_e1.py [--limit N]
Kết quả: results/per_image.csv, results/summary.csv, results/acc5_by_tier.png
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "experiments/lane_curvature"))
from lane_curvature.data import SCREENED, TIERS, load_samples  # noqa: E402
from lane_curvature.features import ROWS, SIZE, LanePoints, Observations, observe, ridge_response  # noqa: E402
from lane_curvature.proposed import PConfig  # noqa: E402
from shared import compare, score  # noqa: E402  (file của Đức, chỉ import)

HERE = Path(__file__).resolve().parent
MANIFEST = REPO / "hao_lane_detection/data/culane/manifest.csv"
GUIDES = ("image", "oracle_line", "oracle_curve")


def points_near_guides(ridge, guides):
    """Lấy điểm ứng viên quanh đường dẫn, chép đúng vòng lặp trong observe() của Đức:
    mỗi hàng, đỉnh của ridge × (0,72 + 0,28·exp(−((x − tâm)/8)²)) trong ±13 px, giữ nếu ridge ≥ 6, trọng số clip(ridge/14, 0,4, 2)."""
    points = []
    for guide in guides:
        indices, positions, strengths = [], [], []
        for row, center in enumerate(guide.round().astype(int)):
            xs = np.arange(max(0, center - 13), min(SIZE[0], center + 14))
            if xs.size == 0:
                continue
            signal = ridge[row, xs]
            preference = .72 + .28 * np.exp(-np.square((xs - center) / 8))
            peak = int(np.argmax(signal * preference))
            if signal[peak] >= 6:
                indices.append(row)
                positions.append(xs[peak])
                strengths.append(np.clip(signal[peak] / 14, .4, 2))
        points.append(LanePoints(np.array(indices, dtype=int), np.array(positions), np.array(strengths)))
    return tuple(points)


def straight_fit(truth):
    """Đường thẳng khớp nhãn mỗi biên: x = m·y + c trên 22 hàng (bình phương tối thiểu)."""
    return np.array([np.polyval(np.polyfit(ROWS, side, 1), ROWS) for side in truth])


def observations_for(image, truth, guide_kind):
    """Observations cho từng biến thể đường dẫn; 'image' = observe gốc của Đức."""
    if guide_kind == "image":
        return observe(image)
    guides = straight_fit(truth) if guide_kind == "oracle_line" else truth
    ridge = ridge_response(image)
    return Observations(ridge, guides, points_near_guides(ridge, guides))


def run(samples, config):
    """Chạy 3 biến thể × 3 phương pháp trên mọi ảnh; trả DataFrame một dòng / (ảnh, biến thể, phương pháp)."""
    rows = []
    for i, sample in enumerate(samples):
        image = sample.read_image()
        for guide_kind in GUIDES:
            methods, chosen = compare(observations_for(image, sample.truth, guide_kind), config)
            for method, prediction in methods.items():
                rows.append(score(sample, method, prediction, guide=guide_kind))
        print(f"\r{i + 1}/{len(samples)}", end="", flush=True)
    print()
    return pd.DataFrame(rows)


def summarize(frame):
    """Acc@5 (%) theo tầng × phương pháp × đường dẫn, cho toàn EVAL và nhóm qua sàng lọc."""
    tables = []
    for scope, subset in (("all", frame), ("screened", frame[frame.visibility == SCREENED])):
        table = subset.pivot_table(index=["guide", "method"], columns="tier", values="acc5", aggfunc="mean") * 100
        table = table[list(TIERS)]
        table["tất_cả"] = subset.groupby(["guide", "method"]).acc5.mean() * 100
        tables.append(table.assign(scope=scope))
    return pd.concat(tables).round(2)


def plot(summary, path):
    """Biểu đồ cột Acc@5 theo tầng: mỗi nhóm cột = phương pháp × đường dẫn."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = summary[summary.scope == "all"].drop(columns=["scope", "tất_cả"])
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    colors = {"image": "#9e9e9e", "oracle_line": "#1e88e5", "oracle_curve": "#43a047"}
    for ax, method in zip(axes, ("B0", "B1", "P")):
        for k, guide in enumerate(GUIDES):
            values = data.loc[(guide, method)].values
            ax.bar(np.arange(3) + (k - 1) * 0.27, values, 0.27, color=colors[guide], label=guide)
            for x, v in zip(np.arange(3) + (k - 1) * 0.27, values):
                ax.text(x, v + 1, f"{v:.0f}", ha="center", fontsize=7)
        ax.set_xticks(range(3), ["gần thẳng", "cong nhẹ", "cong rõ"])
        ax.set_title(method)
        ax.set_ylim(0, 105)
    axes[0].set_ylabel("Acc@5 (%)")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main():
    """Đọc EVAL, chạy, lưu kết quả và in bảng."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    samples = load_samples(MANIFEST, "eval", limit=args.limit)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    frame = run(samples, PConfig())
    frame.to_csv(out / "per_image.csv", index=False)
    summary = summarize(frame)
    summary.to_csv(out / "summary.csv")
    plot(summary, out / "acc5_by_tier.png")
    print(summary.to_string())


if __name__ == "__main__":
    main()
