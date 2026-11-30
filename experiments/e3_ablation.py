"""
Thí nghiệm E3 — Ablation bước ② (khử chiếu sáng) của phương pháp đề xuất P_row.

Câu hỏi: bỏ bước ② (giữ nguyên mọi bước và tham số khác) thì P có tụt về gần baseline ở điều kiện có bóng không?

Phương pháp so sánh (tham số khoá từ DEV, không chỉnh trên EVAL):
    B2     : baseline chính, adaptive_local(block 75, offset 5) — làm mốc
    P_row  : ① xám+Gauss3 → ② ln(I+1) − ln(median₁₅(I)+1) → ③ σ_W(31) → ④ σ_W/m(y) > 2 VÀ σ_W > 0.05 → ⑤ hậu xử lý
    P-②    : như P_row nhưng bước ② chỉ còn ln(I+1) (bỏ trừ nền median; giữ ln để ngưỡng 0.05 cùng thang đo)
    P-②-ln : bỏ cả ln (tham khảo: có trong bảng A và B, không vẽ)

Phần A — bóng thật : EVAL có ổ gà (171 ảnh), báo cáo theo tier bóng vẽ tay.
Phần B — bóng nhân tạo: 59 ảnh EVAL tier_1 có ổ gà tối rõ (darkness ≤ 0.9), cùng ảnh ở 3 điều kiện
         không bóng / bóng mép mềm / bóng mép sắc (bóng đè ổ gà + ~30% mặt đường, k = 0.4, seed cố định).

Cách chạy (từ thư mục gốc repo; metadata cần cột shadow_tier):
    .venv/bin/python experiments/e3_ablation.py [--metadata path] [--output-dir dir]
"""
import argparse
import dataclasses
import sys
from functools import partial
from pathlib import Path
from typing import Dict, List

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "experiments", ROOT / "experiments" / "synthetic_shadow" / "code"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from pothole_shadow import RoadDataset  # noqa: E402
from pothole_shadow.baselines import adaptive_local  # noqa: E402
from pothole_shadow.core import apply_shadow  # noqa: E402
from pothole_shadow.evaluation import evaluate, evaluate_methods, summarize_by_group  # noqa: E402
from pothole_shadow.evaluation.runner import ensure_mask_shape  # noqa: E402
from pothole_shadow.proposed import p_row, texture_segment  # noqa: E402
from e1_diagnostic import make_diagnostic_overlay  # noqa: E402  (cùng bảng màu với E1)
from run_synthetic import shadow_over_pothole  # noqa: E402  (cùng cách tạo bóng với experiments/synthetic_shadow)

# Tham số đã chốt — đổi P_PARAMS khi E2 chốt cấu hình mới rồi chạy lại.
P_PARAMS = dict(median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05)
B2_PARAMS = dict(block_size=75, offset=5)

METHODS = {
    "B2": partial(adaptive_local, **B2_PARAMS),
    "P_row": partial(p_row, **P_PARAMS),
    "P-②": partial(texture_segment, illum="log", **P_PARAMS),
}
REF_METHODS = {"P-②-ln": partial(texture_segment, illum="none", **P_PARAMS)}
MAIN = list(METHODS)
# Bảng màu phân loại (thứ tự cố định, đã kiểm tra mù màu bằng dataviz/validate_palette.js)
COLORS = {"B2": "#257de0", "P_row": "#f47230", "P-②": "#00b894", "P-②-ln": "#f2a600"}
LABELS = {"B2": "B2 (baseline)", "P_row": "Có ② (P_row)", "P-②": "Không ②", "P-②-ln": "Bỏ cả ln + median"}

TIER_ORDER = ["tier_1", "tier_2", "tier_3"]
K = 0.4
CONDITIONS = {"none": "Không bóng", "soft": "Bóng mép mềm", "sharp": "Bóng mép sắc"}
EDGE_SIGMA = {"soft": 4.0, "sharp": 0.0}

REPORT_COLS = [
    "n_images", "micro_precision", "micro_recall", "micro_f1", "micro_iou",
    "micro_obj_precision", "micro_obj_recall", "macro_damage_abs_err",
    "micro_shadow_fp_road_pct", "micro_fp_in_shadow_share", "macro_mcc", "macro_boundary_f1", "macro_hd95", "mean_ms",
]
KEY_COLS = ["n_images", "micro_precision", "micro_recall", "micro_f1", "micro_iou",
            "micro_obj_precision", "micro_obj_recall", "macro_damage_abs_err", "micro_shadow_fp_road_pct"]
LEGEND = [((0, 220, 90), "TP"), ((235, 60, 30), "FP trong bóng"), ((245, 200, 30), "FP ngoài bóng"),
          ((40, 120, 255), "FN"), ((0, 230, 255), "viền bóng")]


# ----------------------------------------------------------------------------
# Tiện ích
# ----------------------------------------------------------------------------
def ordered(df: pd.DataFrame, col: str, cats: List[str], methods: List[str]) -> pd.DataFrame:
    out = df.copy()
    out["method"] = pd.Categorical(out["method"], categories=methods, ordered=True)
    out[col] = pd.Categorical(out[col], categories=cats, ordered=True)
    return out.sort_values(["method", col]).reset_index(drop=True)


def rgb_of(sample) -> np.ndarray:
    return cv2.cvtColor(sample.image_bgr, cv2.COLOR_BGR2RGB)


def sanity_check_p_row(ds: RoadDataset, n: int = 3) -> float:
    """p_row (bản chính) và texture_segment(illum='median') phải cho cùng mask → P-② chỉ khác đúng bước ②."""
    worst = 0.0
    for i in range(min(n, len(ds))):
        s = ds[i]
        a = p_row(rgb_of(s), s.lane_mask, **P_PARAMS)
        b = texture_segment(rgb_of(s), s.lane_mask, illum="median", **P_PARAMS)
        worst = max(worst, float(np.mean(a != b)))
    return worst


def shade(sample, i: int, cond: str):
    """Bản sao sample với bóng nhân tạo (I' = I·k trong bóng); shadow_mask = vùng bóng để đo tô nhầm trong bóng."""
    if cond == "none":
        return sample
    hard, soft = shadow_over_pothole(sample, seed=2000 + i, edge_sigma=EDGE_SIGMA[cond])
    bgr = cv2.cvtColor(apply_shadow(rgb_of(sample), soft, K), cv2.COLOR_RGB2BGR)
    return dataclasses.replace(sample, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8))


def overlay_panel(ax, sample, method: str = None):
    """Vẽ ảnh + màu chẩn đoán (TP/FP trong bóng/FP ngoài bóng/FN); trả dict metric nếu có method."""
    rgb, lane, gt = rgb_of(sample), sample.lane_mask, sample.pothole_mask
    sh = ensure_mask_shape(sample.shadow_mask, lane.shape[:2])
    sh = sh if sh is not None else np.zeros_like(lane)
    if method is None:
        empty = np.zeros_like(lane)
        ax.imshow(make_diagnostic_overlay(rgb, empty, empty, lane, sh))
        m = None
    else:
        pred = METHODS[method](rgb, lane)
        m = evaluate(pred, gt, lane_mask=lane, shadow_mask=sh)
        ax.imshow(make_diagnostic_overlay(rgb, pred.astype(np.uint8), gt, lane, sh))
    ax.set_xticks([]), ax.set_yticks([])
    return m


def add_legend(fig):
    fig.legend(handles=[mpatches.Patch(color=np.array(c) / 255, label=l) for c, l in LEGEND],
               loc="lower center", ncol=5, fontsize=9)


def _style(ax, ylabel: str):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#9c9c9c")
    ax.tick_params(colors="#444444", labelsize=9)
    ax.yaxis.grid(True, color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel, fontsize=9, color="#444444")


def _bars(ax, x, heights, color, width, labels):
    ax.bar(x, heights, width=width, color=color, edgecolor="white", linewidth=2)
    for xi, h, lab in zip(x, heights, labels):
        ax.text(xi, h, lab, ha="center", va="bottom", fontsize=8, color="#222222")


def summary_figure(summ_a: pd.DataFrame, summ_b: pd.DataFrame, per_b: pd.DataFrame, n_b: int, out_path: Path):
    """Hình tóm tắt E3: có / không có bước ② — bóng nhân tạo (a, b) và bóng thật tier_2 (c, d)."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    w = 0.25

    # (a) F1 theo điều kiện bóng, cùng ảnh
    ax = axes[0, 0]
    methods = MAIN  # chỉ B2, có ②, không ② (P-②-ln không đưa vào hình)
    for j, m in enumerate(methods):
        g = summ_b[summ_b.method == m].set_index("condition").reindex(list(CONDITIONS))
        x = np.arange(len(CONDITIONS)) + (j - (len(methods) - 1) / 2) * w
        labs = [f"{f:.3f}" if c == "none" else f"{f:.3f}\n{k:.0%}"
                for c, f, k in zip(g.index, g.micro_f1, g.f1_keep)]
        _bars(ax, x, g.micro_f1.values, COLORS[m], w, labs)
    ax.set_xticks(range(len(CONDITIONS)), list(CONDITIONS.values()))
    _style(ax, "F1 (micro)")
    ax.set_ylim(0, summ_b.micro_f1.max() * 1.3)
    ax.set_title(f"(a) Bóng nhân tạo k = {K}, cùng {n_b} ảnh — F1 (dòng 2: % F1 giữ được so với không bóng)",
                 fontsize=10, loc="left")

    # (b) Tô nhầm trong / ngoài bóng, bóng mép sắc
    ax = axes[0, 1]
    sharp = per_b[per_b.condition == "sharp"].groupby("method")[["fp", "fp_in_shadow", "road_area"]].sum()
    for j, m in enumerate(methods):
        inside = 100 * sharp.loc[m, "fp_in_shadow"] / sharp.loc[m, "road_area"]
        outside = 100 * (sharp.loc[m, "fp"] - sharp.loc[m, "fp_in_shadow"]) / sharp.loc[m, "road_area"]
        ax.bar(j, inside, width=0.55, color=COLORS[m], edgecolor="white", linewidth=2)
        ax.bar(j, outside, bottom=inside, width=0.55, color=COLORS[m], alpha=0.35, hatch="///",
               edgecolor="white", linewidth=2)
        ax.text(j, inside / 2, f"{inside:.1f}", ha="center", va="center", fontsize=8, color="#111111")
        if outside > 1.5:
            ax.text(j, inside + outside / 2, f"{outside:.1f}", ha="center", va="center", fontsize=8, color="#111111")
        ax.text(j, inside + outside, f"tổng {inside + outside:.1f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(methods)), [LABELS[m] for m in methods], fontsize=8)
    _style(ax, "% mặt đường bị tô nhầm")
    ax.legend(handles=[mpatches.Patch(facecolor="#777777", label="trong bóng"),
                       mpatches.Patch(facecolor="#777777", alpha=0.35, hatch="///", label="ngoài bóng")],
              fontsize=8, frameon=False, loc="upper left")
    ax.set_title("(b) Bóng mép sắc — tô nhầm nằm ở đâu", fontsize=10, loc="left")

    # (c) + (d) Bóng thật, EVAL tier_2
    t2 = summ_a[summ_a.tier == "tier_2"].set_index("method")
    n2 = int(t2.loc["B2", "n_images"])
    ax = axes[1, 0]
    for j, m in enumerate(MAIN):
        _bars(ax, [j], [t2.loc[m, "micro_f1"]], COLORS[m], 0.55, [f"{t2.loc[m, 'micro_f1']:.3f}"])
    ax.set_xticks(range(len(MAIN)), [LABELS[m] for m in MAIN], fontsize=8)
    _style(ax, "F1 (micro)")
    ax.set_ylim(0, t2.micro_f1.max() * 1.25)
    ax.set_title(f"(c) Bóng thật — EVAL tier_2 ({n2} ảnh) — F1", fontsize=10, loc="left")

    ax = axes[1, 1]
    groups = [("micro_shadow_fp_road_pct", "Tô nhầm trong bóng"), ("macro_damage_abs_err", "Sai số % hư hỏng")]
    for j, m in enumerate(MAIN):
        x = np.arange(len(groups)) + (j - 1) * 0.25
        vals = [t2.loc[m, c] for c, _ in groups]
        _bars(ax, x, vals, COLORS[m], 0.25, [f"{v:.2f}" for v in vals])
    ax.set_xticks(range(len(groups)), [g for _, g in groups])
    _style(ax, "điểm % mặt đường (thấp hơn = tốt hơn)")
    ax.set_title(f"(d) Bóng thật — EVAL tier_2 ({n2} ảnh) — lỗi do bóng", fontsize=10, loc="left")

    fig.legend(handles=[mpatches.Patch(color=COLORS[m], label=LABELS[m]) for m in methods],
               loc="lower center", ncol=3, fontsize=9, frameon=False)
    fig.suptitle("E3 — Có / không có bước ② (khử chiếu sáng)", fontweight="bold", fontsize=13)
    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def md_table(df: pd.DataFrame, cols: List[str]) -> str:
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df[cols].iterrows():
        lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Phần A — bóng thật trên EVAL, theo tier
# ----------------------------------------------------------------------------
def part_a(ds: RoadDataset, out: Path) -> Dict[str, object]:
    per = evaluate_methods(ds, {**METHODS, **REF_METHODS})
    per.to_csv(out / "e3a_per_image.csv", index=False)
    methods = MAIN + list(REF_METHODS)
    summ = ordered(summarize_by_group(per, ("method", "tier")), "tier", TIER_ORDER, methods)
    summ[["method", "tier"] + REPORT_COLS].to_csv(out / "e3a_summary_tier.csv", index=False)


    # Ảnh minh hoạ chọn theo tier / độ bóng, KHÔNG theo kết quả
    one = per[per.method == "B2"]
    ids = list(one[one.tier == "tier_1"].nlargest(1, "gt_area").sample_id)
    ids += list(one[one.tier == "tier_2"].nlargest(2, "shadow_ratio_percent").sample_id)
    ids += list(one[one.tier == "tier_3"].nlargest(3, "shadow_ratio_percent").sample_id)
    idx = {sid: i for i, sid in enumerate(ds.df.sample_id)}
    cols = ["Ảnh + viền bóng"] + MAIN
    fig, axes = plt.subplots(len(ids), len(cols), figsize=(3.8 * len(cols), 2.5 * len(ids)), squeeze=False)
    for r, sid in enumerate(ids):
        s = ds[idx[sid]]
        overlay_panel(axes[r, 0], s)
        axes[r, 0].set_ylabel(f"{s.shadow_tier}\nbóng {s.shadow_ratio_percent:.0f}%", fontsize=8)
        for c, m in enumerate(MAIN, start=1):
            mt = overlay_panel(axes[r, c], s, m)
            axes[r, c].set_title(f"{m}  P={mt['precision']:.2f} R={mt['recall']:.2f} IoU={mt['iou']:.2f}", fontsize=8)
        if r == 0:
            axes[0, 0].set_title(cols[0], fontsize=9)
    add_legend(fig)
    fig.suptitle("E3-A — Ví dụ bóng thật theo tier: B2 vs P_row (có ②) vs P-② (không có ②)", fontweight="bold")
    fig.tight_layout(rect=[0, 0.03, 1, 0.97])
    fig.savefig(out / "fig2_e3a_examples.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    # Ảnh trung gian: đầu ra bước ② và σ_W, có vs không có ②, trên ảnh tier_3
    s = ds[idx[ids[-1]]]
    full = p_row(rgb_of(s), s.lane_mask, return_steps=True, **P_PARAMS)
    abl = texture_segment(rgb_of(s), s.lane_mask, illum="log", return_steps=True, **P_PARAMS)
    road = s.lane_mask > 0
    panels = [(full.steps["gray"], "Ảnh xám", "gray"),
              (full.steps["illum_out"], "CÓ ②: ln I − ln median₁₅", "gray"),
              (full.steps["sigma_w"], "CÓ ②: độ nhám σ_W", "magma"),
              (abl.steps["illum_out"], "KHÔNG ②: ln I", "gray"),
              (abl.steps["sigma_w"], "KHÔNG ②: độ nhám σ_W", "magma")]
    fig, axes = plt.subplots(1, 5, figsize=(20, 3.4))
    for ax, (img, title, cmap) in zip(axes, panels):
        img = img.astype(np.float32).copy()
        lo, hi = np.percentile(img[road], [1, 99])
        img = np.clip((img - lo) / max(hi - lo, 1e-6), 0, 1)
        img[~road] = 0
        ax.imshow(img, cmap=cmap)
        ax.set_title(title, fontsize=9)
        ax.axis("off")
    fig.suptitle(f"E3-A — Ảnh trung gian có / không có bước ② ({s.sample_id}, {s.shadow_tier}, "
                 f"bóng {s.shadow_ratio_percent:.0f}%)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "fig3_e3a_intermediate.png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    return {"summary": summ, "examples": ids}


# ----------------------------------------------------------------------------
# Phần B — bóng nhân tạo có kiểm soát trên cùng ảnh
# ----------------------------------------------------------------------------
def part_b(ds: RoadDataset, per_a: pd.DataFrame, out: Path) -> Dict[str, object]:
    pick = per_a[(per_a.method == "B2") & (per_a.tier == "tier_1") & per_a.is_dark_pothole]
    idx = {sid: i for i, sid in enumerate(ds.df.sample_id)}
    base = [ds[idx[sid]] for sid in pick.sample_id]

    frames = []
    for cond in CONDITIONS:
        df = evaluate_methods([shade(s, i, cond) for i, s in enumerate(base)], {**METHODS, **REF_METHODS})
        df["condition"] = cond
        frames.append(df)
    per = pd.concat(frames, ignore_index=True)
    per.to_csv(out / "e3b_per_image.csv", index=False)
    summ = ordered(summarize_by_group(per, ("method", "condition")), "condition", list(CONDITIONS),
                   MAIN + list(REF_METHODS))
    f1_none = summ[summ.condition == "none"].set_index("method")["micro_f1"]
    summ["f1_keep"] = [f / f1_none[m] for m, f in zip(summ.method, summ.micro_f1)]
    summ[["method", "condition"] + REPORT_COLS + ["f1_keep"]].to_csv(out / "e3b_summary_shadow.csv", index=False)


    # 2 ảnh minh hoạ chọn theo diện tích ổ gà (phân vị 50 và 75), không theo kết quả
    order_area = np.argsort([(s.pothole_mask > 0).sum() for s in base])
    picks = [int(order_area[len(base) // 2]), int(order_area[int(len(base) * 0.75)])]
    rows = [(i, c) for i in picks for c in ("none", "sharp")]
    fig, axes = plt.subplots(len(rows), 1 + len(MAIN), figsize=(3.8 * (1 + len(MAIN)), 2.5 * len(rows)), squeeze=False)
    for r, (i, cond) in enumerate(rows):
        s = shade(base[i], i, cond)
        overlay_panel(axes[r, 0], s)
        axes[r, 0].set_ylabel(f"{CONDITIONS[cond]}\n{base[i].sample_id[:7]}…", fontsize=8)
        for c, m in enumerate(MAIN, start=1):
            mt = overlay_panel(axes[r, c], s, m)
            axes[r, c].set_title(f"{m}  P={mt['precision']:.2f} R={mt['recall']:.2f} IoU={mt['iou']:.2f}", fontsize=8)
    axes[0, 0].set_title("Ảnh + viền bóng", fontsize=9)
    add_legend(fig)
    fig.suptitle("E3-B — Cùng ảnh, không bóng vs bóng nhân tạo mép sắc: B2 vs P_row vs P-②", fontweight="bold")
    fig.tight_layout(rect=[0, 0.03, 1, 0.97])
    fig.savefig(out / "fig4_e3b_examples.png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return {"summary": summ, "per": per, "n": len(base), "examples": [base[i].sample_id for i in picks]}


def main() -> None:
    ap = argparse.ArgumentParser(description="E3 — Ablation bước ② của P_row.")
    ap.add_argument("--output-dir", type=Path, default=ROOT / "experiments" / "outputs" / "e3")
    ap.add_argument("--metadata", type=Path, default=None, help="Mặc định data/metadata.csv")
    args = ap.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)

    ds = RoadDataset(split="eval", only_potholes=True, root_dir=ROOT, metadata_path=args.metadata)
    if "shadow_tier" not in ds.df.columns:
        sys.exit("metadata.csv thiếu cột shadow_tier — chạy `git checkout data/metadata.csv` "
                 "hoặc `python scripts/04_calculate_tiers_from_masks.py` rồi chạy lại.")
    assert set(ds.df["split"]) == {"eval"}, "E3 chỉ chạy trên EVAL"
    diff = sanity_check_p_row(ds)
    print(f"[E3] {len(ds)} ảnh EVAL; kiểm tra p_row ≡ texture_segment(median): tỉ lệ pixel khác = {diff:.6f}")

    a = part_a(ds, out)
    per_a = pd.read_csv(out / "e3a_per_image.csv")
    b = part_b(ds, per_a, out)
    summary_figure(a["summary"], b["summary"], b["per"], b["n"], out / "fig1_e3_summary.png")

    keep = ["method", "tier"] + KEY_COLS
    keep_b = ["method", "condition"] + KEY_COLS + ["f1_keep"]
    md = ["# E3 — kết quả tự sinh (xem phân tích ở docs/E3_EXPERIMENT.md)\n",
          f"B2 `{B2_PARAMS}` · P `{P_PARAMS}` · kiểm tra p_row ≡ texture_segment(median): {diff:.6f}\n",
          "## A — Bóng thật, EVAL theo tier\n", md_table(a["summary"], keep),
          f"\nẢnh minh hoạ: {', '.join(a['examples'])}\n",
          f"## B — Bóng nhân tạo k = {K}, {b['n']} ảnh EVAL tier_1 ổ gà tối rõ\n", md_table(b["summary"], keep_b),
          f"\nẢnh minh hoạ: {', '.join(b['examples'])}"]
    (out / "e3_summary.md").write_text("\n".join(md), encoding="utf-8")

    pd.set_option("display.width", 220)
    print("\n=== A — bóng thật ===\n", a["summary"][keep].round(3).to_string(index=False))
    print("\n=== B — bóng nhân tạo ===\n", b["summary"][keep_b].round(3).to_string(index=False))
    print(f"\n[E3] Đã xuất tại {out}")


if __name__ == "__main__":
    main()
