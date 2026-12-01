"""E3 (Hà) — ablation P trên EVAL: bỏ từng thành phần, giữ nguyên phần còn lại.

| Biến thể      | Bỏ gì                                   | Thành phần đó nhằm xử lý                      |
| P_noK         | độ vồng K (ridge_k → ∞): chỉ còn thẳng  | đường cong — thành phần chính của P           |
| P_sepK        | chia sẻ K giữa hai biên                 | biên yếu (ít điểm) mượn độ cong của biên mạnh |
| P_noanchor    | neo độ dốc Hough (ridge_slope = 0)      | ngoại suy xuống vùng nắp ca-pô                |
| P_fixedh      | dò h quanh điểm tụ (chỉ dùng h0)         | sai số ước lượng chân trời                    |
| P_nohood      | hiệu chỉnh ngoại suy vùng ca-pô          | độ cong nằm dưới nắp ca-pô (không thấy vạch)  |
| P_band        | cửa sổ trượt → dải cố định quanh Hough   | gom điểm bám theo vạch cong                    |
|               | (cùng ridge_slope 200 như bản dải cũ)     |                                               |

Chạy:  python experiments/ha/e3_ablation.py
Ra:    experiments/outputs/ha/e3/ {per_image.csv, summary.csv, delta_from_p_pp.csv, ablation.png}
"""
from shared import (TIER_VI, TIERS, arguments, hyperbola_ransac, methods_for, np, pd, plt, read_config,
                    replace, run, save_fig, save_summary, tier_table)


def main():
    args, samples = arguments("e3", "eval")
    cfg = read_config(args.params)
    variants = {
        "P_noK": replace(cfg, ridge_k=1e9),
        "P_sepK": replace(cfg, shared_k=False),
        "P_noanchor": replace(cfg, ridge_slope=0.0),
        "P_fixedh": replace(cfg, h_offsets=(0.0,)),
        "P_nohood": replace(cfg, hood_alpha=1.0, hood_beta=0.0),
        "P_band": replace(cfg, collect="band", ridge_slope=200.0),
    }
    methods = methods_for(cfg, {n: (hyperbola_ransac, {"cfg": c}) for n, c in variants.items()})
    frame = run(samples, methods, args.workers)
    save_summary(frame, args.output_dir)
    acc = tier_table(frame)[list(methods)]
    delta = acc.sub(acc["P"], axis=0).drop(columns="P")
    delta.round(2).to_csv(args.output_dir / "delta_from_p_pp.csv")
    pd.set_option("display.width", 200)
    print("Acc@5 (%):\n", acc.round(2).to_string())
    print("\nChênh lệch so với P đầy đủ (điểm %):\n", delta.round(2).to_string())

    fig, ax = plt.subplots(figsize=(9, 4))
    names = list(delta.columns)
    x = np.arange(len(names))
    for k, tier in enumerate(TIERS):
        ax.bar(x + (k - 1) * .27, delta.loc[tier, names], .27, label=TIER_VI[tier])
    ax.axhline(0, color="k", lw=.8)
    ax.set_xticks(x, names)
    ax.set_ylabel("Δ Acc@5 so với P (điểm %)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=.3)
    ax.set_title("E3 — bỏ từng thành phần của P (âm = thành phần đó có ích)")
    save_fig(fig, args.output_dir / "ablation.png")


if __name__ == "__main__":
    main()
