"""
Thí nghiệm E1 — Chứng cứ thách thức (Challenge Evidence) trên tập EVAL.

Chạy các baseline trong BASELINES (B0–B6) trên toàn bộ 171 ảnh EVAL có ổ gà đã được
phân tầng bóng bằng tay (tier_1 / tier_2 / tier_3), xuất ra đầy đủ bảng số liệu,
biểu đồ xu hướng, >= 3 ảnh thất bại tiêu biểu và phép thử đối chứng bóng có kiểm soát
phục vụ trực tiếp cho Mục 4 Báo cáo ("Phân tích thách thức").

Cách chạy:
    python experiments/e1_diagnostic.py
"""
import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import BASELINES, adaptive_local, otsu_global
from pothole_shadow.core import apply_shadow, synthetic_shadow
from pothole_shadow.evaluation import (
    aggregate,
    ensure_mask_shape,
    evaluate,
    evaluate_methods,
    pothole_darkness,
    summarize_by_group,
)
from pothole_shadow.evaluation.runner import MethodParams

TIER_ORDER = ["tier_1", "tier_2", "tier_3"]
TIER_LABELS = {
    "tier_1": "Tier 1\n(Ít/không bóng)",
    "tier_2": "Tier 2\n(Bóng vừa 5–30%)",
    "tier_3": "Tier 3\n(Bóng nặng / đè ổ gà)",
}
PLOT_METHODS = [
    "B2_adaptive_local", "B3_relative_median", "B0_otsu_global",
    "B4_wang", "B5_jakstys", "B6_adaptive_threshold_v2",
]
METHOD_STYLES = {
    "B2_adaptive_local": {"label": "B2: Adaptive Local (Baseline chính)", "color": "#1f77b4", "marker": "o", "lw": 2.4},
    "B3_relative_median": {"label": "B3: Relative Median", "color": "#ff7f0e", "marker": "s", "lw": 1.8},
    "B0_otsu_global": {"label": "B0: Otsu Global (TOPIC §8)", "color": "#d62728", "marker": "^", "lw": 1.8},
    "B4_wang": {"label": "B4: Wang", "color": "#2ca02c", "marker": "D", "lw": 1.8},
    "B5_jakstys": {"label": "B5: Jakštys", "color": "#9467bd", "marker": "P", "lw": 1.8},
    "B6_adaptive_threshold_v2": {"label": "B6: Adaptive Threshold v2", "color": "#8c564b", "marker": "X", "lw": 1.8},
}

REPORT_COLS = [
    "method",
    "tier",
    "n_images",
    "micro_precision",
    "micro_recall",
    "micro_f1",
    "micro_iou",
    "micro_obj_precision",
    "micro_obj_recall",
    "macro_damage_abs_err",
    "micro_shadow_fp_road_pct",
    "micro_fp_in_shadow_share",
    "micro_shadow_fp_rate",
    "mean_ms",
]


def _order_tiers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["tier"] = pd.Categorical(out["tier"], categories=TIER_ORDER, ordered=True)
    return out.sort_values(["method", "tier"]).reset_index(drop=True)


def compute_confounder_stats(per_image: pd.DataFrame) -> pd.DataFrame:
    """
    Thống kê các yếu tố ngoài bóng giữa 3 tầng (diện tích mặt đường, % diện tích ổ gà,
    độ tối ổ gà) để chứng minh các chiều khó khác ổn định giữa các tầng.
    """
    one = per_image[per_image["method"] == "B2_adaptive_local"].copy()
    one["gt_pct_of_road"] = 100.0 * one["gt_area"] / one["road_area"].clip(lower=1)
    rows = []
    for tier in TIER_ORDER:
        g = one[one["tier"] == tier]
        if g.empty:
            continue
        rows.append(
            {
                "tier": tier,
                "n_images": len(g),
                "mean_shadow_pct": g["shadow_ratio_percent"].mean(),
                "n_overlap_pothole": int(g["shadow_overlaps_pothole"].sum()),
                "median_road_area_px": g["road_area"].median(),
                "median_gt_pct_of_road": g["gt_pct_of_road"].median(),
                "median_pothole_darkness": g["darkness"].median(),
                "pct_dark_potholes": 100.0 * g["is_dark_pothole"].mean(),
            }
        )
    return pd.DataFrame(rows)


def plot_tier_trends(summary_all: pd.DataFrame, summary_dark: pd.DataFrame, out_path: Path) -> None:
    """Vẽ biểu đồ 2x2 đường cong suy giảm theo 3 tầng bóng (toàn bộ EVAL và tập con ổ gà tối)."""
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.2))
    metrics_cfg = [
        ("micro_precision", "Micro-Precision (↓ khi bóng tăng)", (0, 0)),
        ("micro_iou", "Micro-IoU (↓ khi bóng tăng)", (0, 1)),
        ("macro_damage_abs_err", "Sai số % diện tích hư hỏng (↑ khi bóng tăng)", (1, 0)),
        ("micro_shadow_fp_road_pct", "% Mặt đường bị báo nhầm trong bóng (↑)", (1, 1)),
    ]

    x = np.arange(len(TIER_ORDER))
    counts_all = summary_all[summary_all["method"] == "B2_adaptive_local"].set_index("tier")["n_images"].to_dict()
    counts_dark = summary_dark[summary_dark["method"] == "B2_adaptive_local"].set_index("tier")["n_images"].to_dict()
    xticklabels = [
        f"{TIER_LABELS[t]}\n(all={int(counts_all.get(t, 0))}, tối={int(counts_dark.get(t, 0))})"
        for t in TIER_ORDER
    ]

    for col, title, (r, c) in metrics_cfg:
        ax = axes[r, c]
        for m in PLOT_METHODS:
            st = METHOD_STYLES[m]
            g_all = summary_all[summary_all["method"] == m].set_index("tier").reindex(TIER_ORDER)
            g_dark = summary_dark[summary_dark["method"] == m].set_index("tier").reindex(TIER_ORDER)

            ax.plot(
                x, g_all[col].values,
                marker=st["marker"], color=st["color"], lw=st["lw"],
                label=f"{st['label']} (toàn EVAL)",
            )
            if m == "B2_adaptive_local":
                ax.plot(
                    x, g_dark[col].values,
                    marker=st["marker"], color=st["color"], lw=1.9, ls="--", alpha=0.85,
                    label="B2: Adaptive Local (ổ gà tối ≤ 0.9)",
                )

        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(xticklabels, fontsize=8.5)
        ax.grid(True, linestyle=":", alpha=0.5)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=True, fontsize=9, bbox_to_anchor=(0.5, 0.99))
    fig.suptitle("Thí nghiệm E1: Suy giảm hiệu năng của các Baseline theo cường độ bóng (Tập EVAL)", fontsize=13, fontweight="bold", y=1.03)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def make_diagnostic_overlay(
    rgb: np.ndarray,
    pred: np.ndarray,
    gt: np.ndarray,
    lane: np.ndarray,
    shadow: np.ndarray,
) -> np.ndarray:
    """
    Tô màu chẩn đoán lỗi phân đoạn trong vùng mặt đường:
      - Xanh lá (0, 210, 80)  : TP (đúng ổ gà)
      - Đỏ cam  (235, 60, 30) : FP nằm TRONG vùng bóng (lỗi trực tiếp do thách thức C)
      - Vàng    (245, 200, 30): FP nằm NGOÀI vùng bóng
      - Xanh dương (40,120,255): FN (ổ gà thật bị bỏ sót)
      - Viền xanh lơ          : ranh giới bóng vẽ tay
    """
    out = rgb.copy().astype(np.float32)
    valid = lane > 0
    p = (pred > 0) & valid
    g = (gt > 0) & valid
    sh = (shadow > 0) & valid if shadow is not None else np.zeros_like(valid)

    tp = p & g
    fp_sh = p & ~g & sh
    fp_out = p & ~g & ~sh
    fn = ~p & g

    def blend(mask: np.ndarray, color: Tuple[int, int, int], alpha: float = 0.60) -> None:
        if mask.any():
            out[mask] = (1.0 - alpha) * out[mask] + alpha * np.array(color, dtype=np.float32)

    blend(fp_sh, (235, 60, 30), 0.65)
    blend(fp_out, (245, 200, 30), 0.55)
    blend(fn, (40, 120, 255), 0.70)
    blend(tp, (0, 220, 90), 0.70)

    vis = np.clip(out, 0, 255).astype(np.uint8)
    # Vẽ viền ranh giới mặt đường (xanh lá mảnh) và ranh giới bóng (xanh lơ)
    cnt_lane, _ = cv2.findContours(valid.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(vis, cnt_lane, -1, (0, 220, 0), 2)
    if sh.any():
        cnt_sh, _ = cv2.findContours(sh.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vis, cnt_sh, -1, (0, 230, 255), 2)
    return vis


def select_failure_cases(per_image: pd.DataFrame) -> List[Tuple[str, str]]:
    """
    Chọn có chủ đích 4 ca thất bại tiêu biểu trên tập EVAL đại diện cho các cơ chế hỏng:
      - 2 ca Tier 2 (bóng vừa, ổ gà ngoài nắng -> báo nhầm mảng/mép bóng, sai số hư hỏng cao)
      - 2 ca Tier 3 (bóng nặng / bóng đè trực tiếp lên ổ gà -> vừa báo nhầm vừa bỏ sót hoàn toàn)
    """
    b2 = per_image[per_image["method"] == "B2_adaptive_local"].copy()
    selected: List[Tuple[str, str]] = []

    t2 = b2[b2["tier"] == "tier_2"].sort_values(
        ["shadow_fp_road_pct", "damage_abs_err"], ascending=False
    )
    for rank, (_, r) in enumerate(t2.head(2).iterrows(), start=1):
        selected.append(
            (
                str(r["sample_id"]),
                f"Ca {rank} (Tier 2 – Bóng {r['shadow_ratio_percent']:.1f}%, ổ gà ngoài nắng): FP tập trung dọc mép/đốm bóng",
            )
        )

    t3 = b2[b2["tier"] == "tier_3"].sort_values(
        ["shadow_overlaps_pothole", "damage_abs_err"], ascending=False
    )
    for idx_t3, (_, r) in enumerate(t3.head(2).iterrows(), start=len(selected) + 1):
        ov_txt = "bóng đè ổ gà" if r["shadow_overlaps_pothole"] else "bóng phủ rộng"
        selected.append(
            (
                str(r["sample_id"]),
                f"Ca {idx_t3} (Tier 3 – Bóng {r['shadow_ratio_percent']:.1f}%, {ov_txt}): bỏ sót ổ gà (FN) & phồng % hư hỏng",
            )
        )

    return selected


def plot_failure_cases(
    ds: RoadDataset,
    per_image: pd.DataFrame,
    out_path: Path,
) -> List[Dict[str, object]]:
    """Vẽ lưới 4 ca thất bại tiêu biểu: Ảnh gốc | Nhãn bóng & GT | B0 Otsu | B2 Adaptive Local."""
    cases = select_failure_cases(per_image)
    id_to_idx = {sid: i for i, sid in enumerate(ds.df["sample_id"].tolist())}

    n_rows = len(cases)
    fig, axes = plt.subplots(n_rows, 4, figsize=(17, 3.6 * n_rows))
    if n_rows == 1:
        axes = axes[None, :]

    case_records: List[Dict[str, object]] = []
    for row_i, (sid, caption) in enumerate(cases):
        s = ds[id_to_idx[sid]]
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        lane = s.lane_mask
        gt = s.pothole_mask
        sh = ensure_mask_shape(s.shadow_mask, lane.shape[:2])

        # Cột 1: Ảnh gốc + viền mặt đường + viền ổ gà thật
        col0 = rgb.copy()
        cnt_l, _ = cv2.findContours((lane > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnt_g, _ = cv2.findContours((gt > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(col0, cnt_l, -1, (0, 220, 0), 2)
        cv2.drawContours(col0, cnt_g, -1, (255, 40, 40), 3)

        # Cột 2: Mặt nạ bóng vẽ tay + ổ gà thật
        col1 = rgb.copy().astype(np.float32)
        if sh is not None and (sh > 0).any():
            m_sh = (sh > 0) & (lane > 0)
            col1[m_sh] = 0.55 * col1[m_sh] + 0.45 * np.array([255, 110, 0], dtype=np.float32)
        col1 = np.clip(col1, 0, 255).astype(np.uint8)
        cv2.drawContours(col1, cnt_g, -1, (255, 40, 40), 3)

        # Cột 3: B0 Otsu Global
        pred_b0 = otsu_global(rgb, lane)
        m_b0 = evaluate(pred_b0, gt, lane, sh)
        vis_b0 = make_diagnostic_overlay(rgb, pred_b0, gt, lane, sh)

        # Cột 4: B2 Adaptive Local
        pred_b2 = adaptive_local(rgb, lane)
        m_b2 = evaluate(pred_b2, gt, lane, sh)
        vis_b2 = make_diagnostic_overlay(rgb, pred_b2, gt, lane, sh)

        axes[row_i, 0].imshow(col0)
        axes[row_i, 0].set_title(f"{sid[:24]}\nẢnh gốc + GT (đỏ) + Làn (xanh)", fontsize=9)
        axes[row_i, 1].imshow(col1)
        axes[row_i, 1].set_title(
            f"Nhãn bóng vẽ tay ({s.shadow_tier}, {s.shadow_ratio_percent:.1f}%)\nĐè ổ gà: {'Có' if s.shadow_overlaps_pothole else 'Không'}",
            fontsize=9,
        )
        axes[row_i, 2].imshow(vis_b0)
        axes[row_i, 2].set_title(
            f"B0 Otsu | P={m_b0['precision']:.3f}, R={m_b0['recall']:.2f}, IoU={m_b0['iou']:.3f}\nΔ%hư hỏng={m_b0['damage_abs_err']:.1f} điểm %",
            fontsize=9,
        )
        axes[row_i, 3].imshow(vis_b2)
        axes[row_i, 3].set_title(
            f"B2 Adaptive | P={m_b2['precision']:.3f}, R={m_b2['recall']:.2f}, IoU={m_b2['iou']:.3f}\nΔ%hư hỏng={m_b2['damage_abs_err']:.1f} điểm %",
            fontsize=9,
        )
        for c in range(4):
            axes[row_i, c].axis("off")

        case_records.append(
            {
                "sample_id": sid,
                "tier": s.shadow_tier,
                "shadow_pct": s.shadow_ratio_percent,
                "overlaps": s.shadow_overlaps_pothole,
                "b0_precision": m_b0["precision"],
                "b0_iou": m_b0["iou"],
                "b0_dmg_err": m_b0["damage_abs_err"],
                "b2_precision": m_b2["precision"],
                "b2_recall": m_b2["recall"],
                "b2_iou": m_b2["iou"],
                "b2_dmg_err": m_b2["damage_abs_err"],
            }
        )

    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.06, wspace=0.06, hspace=0.38)
    for row_i, (_, caption) in enumerate(cases):
        bbox = axes[row_i, 0].get_position()
        fig.text(0.02, bbox.y0 - 0.022, caption, fontsize=9.5, fontweight="bold", color="#1a1a1a", ha="left", va="top")

    legend_patches = [
        mpatches.Patch(color=(0 / 255, 220 / 255, 90 / 255), label="TP: Ổ gà phát hiện đúng"),
        mpatches.Patch(color=(235 / 255, 60 / 255, 30 / 255), label="FP trong bóng (lỗi trực tiếp do C)"),
        mpatches.Patch(color=(245 / 255, 200 / 255, 30 / 255), label="FP ngoài bóng"),
        mpatches.Patch(color=(40 / 255, 120 / 255, 255 / 255), label="FN: Ổ gà thật bị bỏ sót"),
        mpatches.Patch(facecolor="none", edgecolor=(0 / 255, 230 / 255, 255 / 255), lw=2, label="Viền vùng bóng vẽ tay"),
    ]
    fig.legend(handles=legend_patches, loc="lower center", ncol=5, frameon=True, fontsize=9.5, bbox_to_anchor=(0.5, 0.005))
    fig.suptitle("Thí nghiệm E1: Các ca ngừng hoạt động tiêu biểu của Baseline dưới bóng đổ (Tập EVAL)", fontsize=14, fontweight="bold", y=0.975)
    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return case_records


def run_controlled_shadow_check(
    ds: RoadDataset,
    dark_thr: float,
    out_csv: Path,
    out_fig: Path,
    method_params: MethodParams | None = None,
) -> pd.DataFrame:
    """
    Đối chứng cô lập nguyên nhân: trên chính các ảnh EVAL tier_1 có ổ gà tối rõ (darkness <= dark_thr),
    giữ cố định 100% mặt đường & ổ gà, chỉ phủ mảng bóng nhân tạo 30% với hệ số k giảm dần.
    """
    ks = [1.0, 0.8, 0.6, 0.4]
    methods = {m: BASELINES[m] for m in PLOT_METHODS}
    params_by_method = method_params or {}
    rows = []
    n_used = 0

    for i, s in enumerate(ds):
        if (s.shadow_tier or "tier_1") != "tier_1":
            continue
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        dark = pothole_darkness(rgb, s.lane_mask, s.pothole_mask)
        if not (np.isfinite(dark) and dark <= dark_thr):
            continue
        n_used += 1
        hard, soft = synthetic_shadow(s.lane_mask, seed=1000 + i, cover=0.30, blob_sigma=40.0, edge_sigma=4.0)
        for k in ks:
            img_k = apply_shadow(rgb, soft, k)
            for mname, fn in methods.items():
                params = params_by_method.get(mname, {}).get(s.sample_id, {})
                pred = fn(img_k, s.lane_mask, **params)
                r = evaluate(pred, s.pothole_mask, s.lane_mask, shadow_mask=hard)
                rows.append({"idx": i, "method": mname, "k": k, **r})

    raw = pd.DataFrame(rows)
    agg_rows = []
    for (mname, k), grp in raw.groupby(["method", "k"]):
        agg_rows.append({"method": mname, "k": k, **aggregate(grp.to_dict("records"))})
    summary = pd.DataFrame(agg_rows).sort_values(["method", "k"], ascending=[True, False]).reset_index(drop=True)
    summary.to_csv(out_csv, index=False)

    fig, axes = plt.subplots(1, 4, figsize=(15.5, 3.6))
    panels = [
        ("micro_precision", "Micro-Precision"),
        ("micro_iou", "Micro-IoU"),
        ("macro_damage_abs_err", "Sai số % hư hỏng (điểm %)"),
        ("micro_shadow_fp_rate", "Tỉ lệ báo nhầm trong bóng"),
    ]
    for ax, (col, title) in zip(axes, panels):
        for mname in PLOT_METHODS:
            st = METHOD_STYLES[mname]
            g = summary[summary["method"] == mname].sort_values("k", ascending=False)
            ax.plot(g["k"], g[col], marker=st["marker"], color=st["color"], lw=st["lw"], label=st["label"])
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.set_xlabel("Hệ số sáng k (1.0 = không bóng → 0.4 = bóng đậm)", fontsize=8.5)
        ax.invert_xaxis()
        ax.grid(True, linestyle=":", alpha=0.5)

    axes[0].legend(fontsize=8, loc="best")
    fig.suptitle(
        f"E1 Đối chứng cô lập nguyên nhân C: Phủ bóng nhân tạo 30% lên {n_used} ảnh EVAL Tier 1 (ổ gà tối ≤ {dark_thr})",
        fontsize=12, fontweight="bold", y=1.04,
    )
    plt.tight_layout()
    fig.savefig(out_fig, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return summary


def write_markdown_summary(
    out_md: Path,
    summary_all: pd.DataFrame,
    summary_dark: pd.DataFrame,
    confounders: pd.DataFrame,
    cases: List[Dict[str, object]],
    ctrl: pd.DataFrame,
    wang_mode: str = "lane",
    jakstys_mode: str = "lane",
) -> None:
    """Xuất bản tóm tắt Markdown sẵn sàng copy số liệu vào Mục 4 Báo cáo."""
    def fmt_table(df: pd.DataFrame, cols: List[str]) -> str:
        sub = df[cols].copy()
        for c in sub.columns:
            if pd.api.types.is_float_dtype(sub[c]):
                sub[c] = sub[c].map(lambda v: "NaN" if pd.isna(v) else f"{v:.3f}")
        headers = "| " + " | ".join(sub.columns) + " |"
        sep = "| " + " | ".join(["---"] * len(sub.columns)) + " |"
        body = ["| " + " | ".join(str(x) for x in row) + " |" for row in sub.itertuples(index=False)]
        return "\n".join([headers, sep, *body])

    short_cols = [
        "method", "tier", "n_images", "micro_precision", "micro_recall",
        "micro_iou", "micro_obj_recall", "macro_damage_abs_err", "micro_shadow_fp_road_pct",
    ]
    lines = [
        "# Tóm tắt kết quả Thí nghiệm E1 (Chứng cứ thách thức – Tập EVAL)",
        "",
        f"Chế độ Wang là `{wang_mode}`. Chế độ Jakštys là `{jakstys_mode}`.",
        "",
        "## 1. Bảng chỉ số theo tầng bóng — Toàn bộ 171 ảnh EVAL có ổ gà",
        fmt_table(summary_all, short_cols),
        "",
        "## 2. Bảng chỉ số theo tầng bóng — Tập con ổ gà tối rõ (`darkness <= 0.9`)",
        fmt_table(summary_dark, short_cols),
        "",
        "## 3. Kiểm soát các yếu tố ngoài bóng giữa 3 tầng",
        fmt_table(confounders, list(confounders.columns)),
        "",
        "## 4. 4 ca ngừng hoạt động tiêu biểu (xem `fig2_e1_failure_cases.png`)",
        fmt_table(pd.DataFrame(cases), list(cases[0].keys())) if cases else "(không có)",
        "",
    ]
    if not ctrl.empty:
        ctrl_cols = ["method", "k", "n_images", "micro_precision", "micro_iou", "macro_damage_abs_err", "micro_shadow_fp_rate"]
        lines += [
            "## 5. Đối chứng cô lập nguyên nhân C bằng bóng nhân tạo trên EVAL Tier 1",
            fmt_table(ctrl, ctrl_cols),
            "",
        ]
    out_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy thí nghiệm E1 (Chứng cứ thách thức) trên tập EVAL.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "experiments" / "outputs" / "e1")
    parser.add_argument("--dark-thr", type=float, default=0.9, help="Ngưỡng darkness để lọc tập con ổ gà tối rõ.")
    parser.add_argument("--no-synthetic", action="store_true", help="Bỏ qua phần đối chứng bóng nhân tạo.")
    parser.add_argument("--wang-mode", choices=("lane", "boxes"), default="lane", help="Vùng xử lý của Wang.")
    parser.add_argument("--jakstys-mode", choices=("lane", "boxes"), default="lane", help="Vùng xử lý của Jakštys.")
    parser.add_argument("--boxes-json", type=Path, default=ROOT / "data" / "boxes.json", help="Tọa độ box cho chế độ boxes.")
    args = parser.parse_args()

    out_dir: Path = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    ds = RoadDataset(split="eval", only_potholes=True, root_dir=ROOT)
    assert set(ds.df["split"]) == {"eval"}, "E1 chỉ được phép chạy trên tập EVAL!"
    method_params = None
    boxed_methods = [
        name for name, mode in (("B4_wang", args.wang_mode), ("B5_jakstys", args.jakstys_mode))
        if mode == "boxes"
    ]
    if boxed_methods:
        manifest = json.loads(args.boxes_json.read_text(encoding="utf-8-sig"))
        boxes_by_id = {sample["sample_id"]: sample["boxes_xywh"] for sample in manifest["samples"]}
        box_params = {
            sample_id: {"mode": "boxes", "boxes": boxes_by_id.get(sample_id, [])}
            for sample_id in ds.df["sample_id"]
        }
        method_params = {name: box_params for name in boxed_methods}
        empty = sum(not params["boxes"] for params in box_params.values())
        print(f"[E1] {', '.join(boxed_methods)}: {empty}/{len(ds)} ảnh không có khung và sẽ trả mask rỗng.")
    print(f"[E1] Bắt đầu đánh giá {len(BASELINES)} baseline trên {len(ds)} ảnh EVAL...")

    per_image = evaluate_methods(ds, BASELINES, dark_thr=args.dark_thr, method_params=method_params)
    per_image.to_csv(out_dir / "e1_per_image.csv", index=False)

    summary_all = _order_tiers(summarize_by_group(per_image, ("method", "tier")))
    summary_dark = _order_tiers(summarize_by_group(per_image[per_image["is_dark_pothole"]], ("method", "tier")))
    confounders = compute_confounder_stats(per_image)

    summary_all[REPORT_COLS].to_csv(out_dir / "e1_summary_all_eval.csv", index=False)
    summary_dark[REPORT_COLS].to_csv(out_dir / "e1_summary_dark_potholes.csv", index=False)
    confounders.to_csv(out_dir / "e1_confounder_stats.csv", index=False)

    plot_tier_trends(summary_all, summary_dark, out_dir / "fig1_e1_tier_trends.png")
    cases = plot_failure_cases(ds, per_image, out_dir / "fig2_e1_failure_cases.png")

    if not args.no_synthetic:
        ctrl = run_controlled_shadow_check(
            ds,
            dark_thr=args.dark_thr,
            out_csv=out_dir / "e1_controlled_shadow.csv",
            out_fig=out_dir / "fig3_e1_controlled_shadow.png",
            method_params=method_params,
        )
    else:
        ctrl = pd.DataFrame()

    write_markdown_summary(
        out_dir / "e1_summary.md", summary_all, summary_dark, confounders, cases, ctrl,
        args.wang_mode, args.jakstys_mode,
    )

    print("\n=== [E1] BẢNG TỔNG HỢP TOÀN TẬP EVAL (171 ẢNH) ===")
    print(summary_all[REPORT_COLS].round(3).to_string(index=False))
    print(f"\n=== [E1] BẢNG TỔNG HỢP Ổ GÀ TỐI RÕ (darkness <= {args.dark_thr}) ===")
    print(summary_dark[REPORT_COLS].round(3).to_string(index=False))
    print(f"\n[E1] Đã xuất toàn bộ bảng CSV, Markdown và hình PNG tại: {out_dir}")


if __name__ == "__main__":
    main()
