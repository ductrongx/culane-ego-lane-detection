"""P-N — vẽ biểu đồ so sánh B2 / P_row / P_sq: P-R-F1, sai số hư hỏng + tô nhầm trên ảnh sạch, recall theo cỡ ổ gà."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
METHODS = ["B2", "P_row", "P_col", "P_cross", "P_and", "P_or", "P_sq151", "P_sq301"]
COLORS = ["#7f7f7f", "#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#ff7f0e", "#d62728"]


def grouped_bars(ax, table: pd.DataFrame, metrics, labels, title):
    """Vẽ cột nhóm: mỗi nhóm một metric, mỗi cột một phương pháp, ghi số trên đầu cột."""
    width = 0.8 / len(METHODS)
    x = np.arange(len(metrics))
    for i, (name, color) in enumerate(zip(METHODS, COLORS)):
        vals = [table.loc[name, m] for m in metrics]
        bars = ax.bar(x + (i - len(METHODS) / 2 + 0.5) * width, vals, width, label=name, color=color)
        ax.bar_label(bars, fmt="%.2f", fontsize=7, padding=1)
    ax.set_xticks(x, labels)
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.3)


def plot_compare(summary: pd.DataFrame, by_size: pd.DataFrame, out_path: Path) -> None:
    """Vẽ 3 ô so sánh và lưu PNG."""
    s = summary.set_index("method")
    empty_err = s.loc["empty", "damage_err"]
    fig, axes = plt.subplots(1, 3, figsize=(18, 4.8))

    grouped_bars(axes[0], s, ["precision", "recall", "f1"], ["Precision", "Recall", "F1"],
                 "Ảnh có ổ gà (393) — cao hơn là tốt hơn")
    axes[0].legend(fontsize=8)

    grouped_bars(axes[1], s, ["damage_err", "fp_road_pct_clean"],
                 ["Sai số % hư hỏng\n(ảnh có ổ gà)", "% mặt đường tô nhầm\n(200 ảnh không ổ gà)"],
                 "Thấp hơn là tốt hơn")
    axes[1].axhline(empty_err, color="black", linestyle=":", linewidth=1)
    axes[1].text(-0.4, empty_err + 0.05, f"dự đoán rỗng: sai số {empty_err:.2f}", fontsize=8)

    grouped_bars(axes[2], by_size.T.loc[METHODS].T.rename(index=str).T, ["nhỏ", "vừa", "lớn"],
                 ["Ổ gà nhỏ", "Ổ gà vừa", "Ổ gà lớn"], "Recall theo kích thước ổ gà")

    fig.tight_layout()
    fig.savefig(out_path, dpi=120)


if __name__ == "__main__":
    plot_compare(pd.read_csv(RESULTS / "summary.csv"), pd.read_csv(RESULTS / "recall_by_size.csv", index_col=0),
                 RESULTS / "fig_compare.png")
