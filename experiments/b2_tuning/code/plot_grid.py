"""B2-T — vẽ heatmap F1 theo (b, c), đường P/R theo b, và sai số % hư hỏng so với dự đoán rỗng."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"


def plot_summary(summary: pd.DataFrame, out_path: Path) -> None:
    """Vẽ 3 ô: heatmap F1, precision/recall theo b ở c = 3 và c = 5, sai số % hư hỏng theo b."""
    b2 = summary[summary.method == "B2"]
    empty_err = summary.loc[summary.method == "empty", "damage_err"].iloc[0]
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))

    f1 = b2.pivot(index="b", columns="c", values="f1").sort_index()
    ax = axes[0]
    im = ax.imshow(f1.values, cmap="viridis", aspect="auto")
    ax.set_xticks(range(len(f1.columns)), f1.columns)
    ax.set_yticks(range(len(f1.index)), f1.index)
    for i, b in enumerate(f1.index):
        for j, c in enumerate(f1.columns):
            weight = "bold" if (b, c) in [(51, 3), (75, 5)] else "normal"
            ax.text(j, i, f"{f1.loc[b, c]:.3f}", ha="center", va="center", color="white", fontsize=9, fontweight=weight)
    ax.set_xlabel("c (offset)")
    ax.set_ylabel("b (cạnh ô)")
    ax.set_title("Micro-F1 (393 ảnh DEV có ổ gà)")
    fig.colorbar(im, ax=ax, fraction=0.046)

    ax = axes[1]
    for c, style in [(3, "-"), (5, "--")]:
        g = b2[b2.c == c].sort_values("b")
        ax.plot(g.b, g.precision, style, marker="o", color="tab:blue", label=f"precision, c={c}")
        ax.plot(g.b, g.recall, style, marker="s", color="tab:orange", label=f"recall, c={c}")
    ax.set_xlabel("b (cạnh ô)")
    ax.set_title("b tăng: recall tăng, precision giảm")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = axes[2]
    for c in [2, 3, 5, 8]:
        g = b2[b2.c == c].sort_values("b")
        ax.plot(g.b, g.damage_err, marker="o", label=f"c={c}")
    ax.axhline(empty_err, color="black", linestyle=":", label=f"dự đoán rỗng ({empty_err:.2f})")
    ax.set_xlabel("b (cạnh ô)")
    ax.set_ylabel("điểm %")
    ax.set_title("Sai số % hư hỏng (thấp hơn là tốt hơn)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=120)


if __name__ == "__main__":
    plot_summary(pd.read_csv(RESULTS / "summary.csv"), RESULTS / "fig_b2_grid.png")
