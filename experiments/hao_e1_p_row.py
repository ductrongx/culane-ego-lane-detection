"""
Thí nghiệm E1 cho phương pháp đề xuất P_row — cùng khuôn với `experiments/e1_diagnostic.py` (baseline).

Chạy B2 (baseline chính) và P_row (phương pháp đề xuất) trên 171 ảnh EVAL có ổ gà đã phân tầng bóng
bằng tay (tier_1 / tier_2 / tier_3), dùng lại các hàm của E1 để số liệu so sánh được trực tiếp:
bảng chỉ số theo tầng, biểu đồ xu hướng, 4 ca thất bại của B2 (cùng ca với E1) xem P_row xử lý thế nào,
và đối chứng bóng nhân tạo trên EVAL tier_1. Tham số P_row đã chốt trên DEV — KHÔNG chỉnh trên EVAL.

Cách chạy:
    python experiments/hao_e1_p_row.py              # đầy đủ
    python experiments/hao_e1_p_row.py --no-synthetic
Tài liệu: docs/hao_P_ROW_EXPERIMENT.md
"""
import argparse
import sys
from pathlib import Path
from typing import Dict, List

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e1_diagnostic as E1  # noqa: E402  (dùng lại hàm của E1 baseline, không sửa file đó)

from pothole_shadow import RoadDataset  # noqa: E402
from pothole_shadow.baselines import BASELINES  # noqa: E402
from pothole_shadow.core import apply_shadow, synthetic_shadow  # noqa: E402
from pothole_shadow.evaluation import (  # noqa: E402
    aggregate,
    ensure_mask_shape,
    evaluate,
    evaluate_methods,
    pothole_darkness,
    summarize_by_group,
)
from pothole_shadow.proposed import PROPOSED  # noqa: E402

METHODS = {"B2_adaptive_local": BASELINES["B2_adaptive_local"], "P_row": PROPOSED["P_row"]}
STYLES = {
    "B2_adaptive_local": {"label": "B2: Adaptive Local (baseline chính)", "color": "#1f77b4", "marker": "o"},
    "P_row": {"label": "P_row (đề xuất)", "color": "#2ca02c", "marker": "D"},
}
PREFIX = "hao_e1p"


def plot_tier_trends(summary_all: pd.DataFrame, summary_dark: pd.DataFrame, out_path: Path) -> None:
    """Biểu đồ 2×2: chỉ số theo 3 tầng bóng, nét liền = toàn EVAL, nét đứt = ổ gà tối rõ."""
    panels = [
        ("micro_precision", "Micro-Precision ↑"),
        ("micro_iou", "Micro-IoU ↑"),
        ("macro_damage_abs_err", "Sai số % diện tích hư hỏng ↓"),
        ("micro_shadow_fp_road_pct", "% mặt đường báo nhầm trong bóng ↓"),
    ]
    x = np.arange(len(E1.TIER_ORDER))
    n_all = summary_all[summary_all.method == "P_row"].set_index("tier")["n_images"].to_dict()
    n_dark = summary_dark[summary_dark.method == "P_row"].set_index("tier")["n_images"].to_dict()
    ticks = [f"{E1.TIER_LABELS[t]}\n(all={int(n_all.get(t, 0))}, tối={int(n_dark.get(t, 0))})" for t in E1.TIER_ORDER]

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2))
    for ax, (col, title) in zip(axes.ravel(), panels):
        for m, st in STYLES.items():
            g_all = summary_all[summary_all.method == m].set_index("tier").reindex(E1.TIER_ORDER)
            g_dark = summary_dark[summary_dark.method == m].set_index("tier").reindex(E1.TIER_ORDER)
            ax.plot(x, g_all[col].values, marker=st["marker"], color=st["color"], lw=2.4, label=f"{st['label']} (toàn EVAL)")
            ax.plot(x, g_dark[col].values, marker=st["marker"], color=st["color"], lw=1.6, ls="--", alpha=0.8,
                    label=f"{st['label']} (ổ gà tối)")
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(ticks, fontsize=8.5)
        ax.grid(True, linestyle=":", alpha=0.5)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=9, bbox_to_anchor=(0.5, 0.99))
    fig.suptitle("E1 – P_row so với B2 theo cường độ bóng (tập EVAL)", fontsize=13, fontweight="bold", y=1.03)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_failure_cases(ds: RoadDataset, per_image: pd.DataFrame, out_path: Path) -> List[Dict[str, object]]:
    """Lưới 4 ca thất bại của B2 (chọn y hệt E1): Ảnh gốc + GT | Nhãn bóng | B2 | P_row."""
    cases = E1.select_failure_cases(per_image)          # chọn theo lỗi của B2 → không chọn ca có lợi cho P_row
    id_to_idx = {sid: i for i, sid in enumerate(ds.df["sample_id"].tolist())}
    fig, axes = plt.subplots(len(cases), 4, figsize=(17, 3.6 * len(cases)), squeeze=False)
    records = []
    for r, (sid, caption) in enumerate(cases):
        s = ds[id_to_idx[sid]]
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        lane, gt = s.lane_mask, s.pothole_mask
        sh = ensure_mask_shape(s.shadow_mask, lane.shape[:2])

        col0 = rgb.copy()
        cnt_l, _ = cv2.findContours((lane > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnt_g, _ = cv2.findContours((gt > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(col0, cnt_l, -1, (0, 220, 0), 2)
        cv2.drawContours(col0, cnt_g, -1, (255, 40, 40), 3)
        col1 = rgb.copy().astype(np.float32)
        if sh is not None and (sh > 0).any():
            m = (sh > 0) & (lane > 0)
            col1[m] = 0.55 * col1[m] + 0.45 * np.array([255, 110, 0], np.float32)
        col1 = np.clip(col1, 0, 255).astype(np.uint8)
        cv2.drawContours(col1, cnt_g, -1, (255, 40, 40), 3)

        axes[r, 0].imshow(col0)
        axes[r, 0].set_title(f"{sid[:24]}\nẢnh gốc + GT (đỏ) + Làn (xanh)", fontsize=9)
        axes[r, 1].imshow(col1)
        axes[r, 1].set_title(f"Nhãn bóng ({s.shadow_tier}, {s.shadow_ratio_percent:.1f}%)\n"
                             f"Đè ổ gà: {'Có' if s.shadow_overlaps_pothole else 'Không'}", fontsize=9)
        rec = {"sample_id": sid, "tier": s.shadow_tier, "shadow_pct": s.shadow_ratio_percent}
        for c, (name, fn) in enumerate(METHODS.items(), start=2):
            pred = fn(rgb, lane)
            m = evaluate(pred, gt, lane, sh)
            axes[r, c].imshow(E1.make_diagnostic_overlay(rgb, pred, gt, lane, sh))
            axes[r, c].set_title(f"{STYLES[name]['label'].split(' (')[0]} | P={m['precision']:.3f}, R={m['recall']:.2f}, "
                                 f"IoU={m['iou']:.3f}\nΔ%hư hỏng={m['damage_abs_err']:.1f} điểm %", fontsize=9)
            key = "b2" if name.startswith("B2") else "prow"
            rec.update({f"{key}_precision": m["precision"], f"{key}_recall": m["recall"],
                        f"{key}_iou": m["iou"], f"{key}_dmg_err": m["damage_abs_err"]})
        for c in range(4):
            axes[r, c].axis("off")
        records.append(rec)

    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.06, wspace=0.06, hspace=0.38)
    for r, (_, caption) in enumerate(cases):
        fig.text(0.02, axes[r, 0].get_position().y0 - 0.022, caption, fontsize=9.5, fontweight="bold", va="top")
    legend = [
        mpatches.Patch(color=(0, 220 / 255, 90 / 255), label="TP"),
        mpatches.Patch(color=(235 / 255, 60 / 255, 30 / 255), label="FP trong bóng"),
        mpatches.Patch(color=(245 / 255, 200 / 255, 30 / 255), label="FP ngoài bóng"),
        mpatches.Patch(color=(40 / 255, 120 / 255, 1.0), label="FN"),
        mpatches.Patch(facecolor="none", edgecolor=(0, 230 / 255, 1.0), lw=2, label="Viền bóng vẽ tay"),
    ]
    fig.legend(handles=legend, loc="lower center", ncol=5, fontsize=9.5, bbox_to_anchor=(0.5, 0.005))
    fig.suptitle("E1 – 4 ca thất bại của B2 (cùng ca với E1): P_row xử lý ra sao (tập EVAL)", fontsize=14,
                 fontweight="bold", y=0.975)
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return records


def run_controlled_shadow(ds: RoadDataset, dark_thr: float, out_csv: Path, out_fig: Path) -> pd.DataFrame:
    """Đối chứng như E1: EVAL tier_1 có ổ gà tối (darkness ≤ dark_thr), phủ bóng nhân tạo 30% với k = 1.0 → 0.4."""
    ks = [1.0, 0.8, 0.6, 0.4]
    rows, n_used = [], 0
    for i, s in enumerate(ds):
        if (s.shadow_tier or "tier_1") != "tier_1":
            continue
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        dark = pothole_darkness(rgb, s.lane_mask, s.pothole_mask)
        if not (np.isfinite(dark) and dark <= dark_thr):
            continue
        n_used += 1
        hard, soft = synthetic_shadow(s.lane_mask, seed=1000 + i, cover=0.30, blob_sigma=40.0, edge_sigma=4.0)  # cùng seed E1
        for k in ks:
            img_k = apply_shadow(rgb, soft, k)
            for name, fn in METHODS.items():
                r = evaluate(fn(img_k, s.lane_mask), s.pothole_mask, s.lane_mask, shadow_mask=hard)
                rows.append({"idx": i, "method": name, "k": k, **r})
    raw = pd.DataFrame(rows)
    summary = pd.DataFrame([{"method": m, "k": k, **aggregate(g.to_dict("records"))}
                            for (m, k), g in raw.groupby(["method", "k"])])
    summary = summary.sort_values(["method", "k"], ascending=[True, False]).reset_index(drop=True)
    summary.to_csv(out_csv, index=False)

    fig, axes = plt.subplots(1, 4, figsize=(15.5, 3.6))
    panels = [("micro_precision", "Micro-Precision"), ("micro_iou", "Micro-IoU"),
              ("macro_damage_abs_err", "Sai số % hư hỏng"), ("micro_shadow_fp_rate", "Tỉ lệ báo nhầm trong bóng")]
    for ax, (col, title) in zip(axes, panels):
        for m, st in STYLES.items():
            g = summary[summary.method == m]
            ax.plot(g["k"], g[col], marker=st["marker"], color=st["color"], lw=2.2, label=st["label"])
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.set_xlabel("Hệ số sáng k (1.0 = không bóng → 0.4 = bóng đậm)", fontsize=8.5)
        ax.invert_xaxis()
        ax.grid(True, linestyle=":", alpha=0.5)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"E1 – Bóng nhân tạo 30% trên {n_used} ảnh EVAL tier_1 (ổ gà tối ≤ {dark_thr}): P_row vs B2",
                 fontsize=12, fontweight="bold", y=1.04)
    plt.tight_layout()
    fig.savefig(out_fig, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return summary


def md_table(df: pd.DataFrame, cols: List[str]) -> str:
    """Bảng Markdown, số thực làm tròn 3 chữ số."""
    sub = df[cols].copy()
    for c in sub.columns:
        if pd.api.types.is_float_dtype(sub[c]):
            sub[c] = sub[c].map(lambda v: "NaN" if pd.isna(v) else f"{v:.3f}")
    lines = ["| " + " | ".join(sub.columns) + " |", "| " + " | ".join(["---"] * len(sub.columns)) + " |"]
    return "\n".join(lines + ["| " + " | ".join(str(x) for x in row) + " |" for row in sub.itertuples(index=False)])


def write_markdown_summary(out_md: Path, summary_all, summary_dark, confounders, cases, ctrl) -> None:
    """Tóm tắt Markdown để chép số liệu vào báo cáo."""
    cols = ["method", "tier", "n_images", "micro_precision", "micro_recall", "micro_f1", "micro_iou",
            "micro_obj_recall", "macro_damage_abs_err", "micro_shadow_fp_road_pct"]
    lines = [
        "# Tóm tắt E1 cho P_row (so với B2) – tập EVAL", "",
        "## 1. Chỉ số theo tầng bóng — toàn bộ 171 ảnh EVAL có ổ gà", md_table(summary_all, cols), "",
        "## 2. Chỉ số theo tầng bóng — tập con ổ gà tối rõ (`darkness <= 0.9`)", md_table(summary_dark, cols), "",
        "## 3. Yếu tố ngoài bóng giữa 3 tầng", md_table(confounders, list(confounders.columns)), "",
        f"## 4. 4 ca thất bại của B2 (xem `fig2_{PREFIX}_failure_cases.png`)",
        md_table(pd.DataFrame(cases), list(cases[0].keys())) if cases else "(không có)", "",
    ]
    if not ctrl.empty:
        lines += ["## 5. Bóng nhân tạo trên EVAL tier_1",
                  md_table(ctrl, ["method", "k", "n_images", "micro_precision", "micro_iou",
                                  "macro_damage_abs_err", "micro_shadow_fp_rate"]), ""]
    out_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    """Chạy toàn bộ E1 cho P_row và xuất bảng, hình, tóm tắt vào output-dir."""
    parser = argparse.ArgumentParser(description="E1 cho P_row (so với B2) trên tập EVAL.")
    parser.add_argument("--output-dir", type=Path, default=E1.ROOT / "experiments" / "outputs" / "hao_e1_p_row")
    parser.add_argument("--dark-thr", type=float, default=0.9)
    parser.add_argument("--no-synthetic", action="store_true")
    args = parser.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)

    ds = RoadDataset(split="eval", only_potholes=True, root_dir=E1.ROOT)
    assert set(ds.df["split"]) == {"eval"}, "Chỉ được chạy trên tập EVAL!"
    print(f"[E1-P_row] Đánh giá {list(METHODS)} trên {len(ds)} ảnh EVAL...")

    per_image = evaluate_methods(ds, METHODS, dark_thr=args.dark_thr)
    per_image.to_csv(out / f"{PREFIX}_per_image.csv", index=False)
    summary_all = E1._order_tiers(summarize_by_group(per_image, ("method", "tier")))
    summary_dark = E1._order_tiers(summarize_by_group(per_image[per_image["is_dark_pothole"]], ("method", "tier")))
    confounders = E1.compute_confounder_stats(per_image)
    summary_all[E1.REPORT_COLS].to_csv(out / f"{PREFIX}_summary_all_eval.csv", index=False)
    summary_dark[E1.REPORT_COLS].to_csv(out / f"{PREFIX}_summary_dark_potholes.csv", index=False)
    confounders.to_csv(out / f"{PREFIX}_confounder_stats.csv", index=False)

    plot_tier_trends(summary_all, summary_dark, out / f"fig1_{PREFIX}_tier_trends.png")
    cases = plot_failure_cases(ds, per_image, out / f"fig2_{PREFIX}_failure_cases.png")
    ctrl = pd.DataFrame() if args.no_synthetic else run_controlled_shadow(
        ds, args.dark_thr, out / f"{PREFIX}_controlled_shadow.csv", out / f"fig3_{PREFIX}_controlled_shadow.png")
    write_markdown_summary(out / f"{PREFIX}_summary.md", summary_all, summary_dark, confounders, cases, ctrl)

    print(summary_all[E1.REPORT_COLS].round(3).to_string(index=False))
    if not ctrl.empty:
        print(ctrl[["method", "k", "micro_precision", "micro_iou", "macro_damage_abs_err", "micro_shadow_fp_rate"]]
              .round(3).to_string(index=False))
    print(f"[E1-P_row] Đã xuất vào: {out}")


if __name__ == "__main__":
    main()
