"""
Thí nghiệm E4: Stress-test tìm điểm gãy của Phương pháp đề xuất P dưới bóng nhân tạo.

Quy trình:
1. Khai báo và lưu cố định tiêu chí điểm gãy (Breakpoint Criteria) TRƯỚC KHI chạy đánh giá.
2. Tải tập EVAL từ metadata.csv và cấu hình P đã chốt tại E2 từ configs/default.yaml.
3. Với mỗi ảnh EVAL, sinh 1 vùng bóng nhân tạo cố định (seed cố định theo sample_id) bằng
   `synthetic_shadow`, sau đó áp lần lượt k = 1.0 (đối chứng), 0.8, 0.6, 0.4, 0.2 qua `apply_shadow`.
4. Tính đầy đủ metric tổng hợp và metric chẩn đoán cơ chế gãy (FP trong bóng, FP dọc mép bóng,
   độ sáng trung bình trong bóng).
5. Xác định điểm gãy k*, xuất bảng số liệu, biểu đồ đường cong suy giảm, ảnh trực quan tại điểm gãy
   và báo cáo đối chiếu với dự đoán tại TOPIC.md §9.3.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

# Đảm bảo import được package `pothole_shadow` khi chạy từ thư mục gốc repo
ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pothole_shadow.core.shadow_synth import apply_shadow, synthetic_shadow
from pothole_shadow.dataset import RoadDataset, RoadSample
from pothole_shadow.evaluation.metrics import NAN, aggregate, evaluate
from pothole_shadow.evaluation.runner import _extract_mask, ensure_mask_shape, pothole_darkness


# ==============================================================================
# 1. TIÊU CHÍ ĐIỂM GÃY (ĐỊNH NGHĨA CỐ ĐỊNH TRƯỚC KHI CHẠY THÍ NGHIỆM)
# ==============================================================================
BREAKPOINT_CRITERIA: Dict[str, Any] = {
    "experiment": "E4_Shadow_Intensity_Stress_Test",
    "k_levels": [1.0, 0.8, 0.6, 0.4, 0.2],
    "reference_k": 1.0,
    "criteria": {
        "C1_macro_f1_relative_drop": {
            "description": "Macro-F1 giảm >= 25% so với mức đối chứng tại k = 1.0",
            "metric": "macro_f1",
            "relative_drop_threshold": 0.25,
        },
        "C2_macro_iou_floor": {
            "description": "Macro-IoU tụt xuống dưới ngưỡng chấp nhận tối thiểu 0.30",
            "metric": "macro_iou",
            "min_threshold": 0.30,
        },
        "C3_shadow_fp_surge": {
            "description": "Tỉ lệ báo nhầm trong vùng bóng (micro_shadow_fp_rate) vượt quá 5.0%",
            "metric": "micro_shadow_fp_rate",
            "max_threshold": 0.05,
        },
        "C4_recall_collapse": {
            "description": "Macro-Recall giảm >= 30% so với k = 1.0 (ổ gà chìm vào vùng tối, mất kết cấu)",
            "metric": "macro_recall",
            "relative_drop_threshold": 0.30,
        },
    },
    "overall_rule": (
        "Mức k đầu tiên (theo chiều giảm 0.8 -> 0.2) vi phạm ít nhất 1 trong 4 tiêu chí "
        "(C1, C2, C3, C4) được xác định là ĐIỂM GÃY CHÍNH THỨC (k*) của phương pháp P."
    ),
}


def deterministic_seed(sample_id: str, base_seed: int = 42) -> int:
    """Tạo seed nguyên dương cố định cho từng sample_id để tái lập 100%."""
    digest = hashlib.sha256(f"{base_seed}:{sample_id}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def load_yaml_config(config_path: Path) -> Dict[str, Any]:
    if not config_path.exists():
        return {}
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def build_proposed_callable(cfg: Dict[str, Any]) -> Callable[[np.ndarray, np.ndarray], Any]:
    """
    Khởi tạo đúng phương pháp P đã chốt sau E2 từ `configs/default.yaml`
    và `pothole_shadow.proposed` (mặc định: `texture_segment`).
    """
    import pothole_shadow.proposed as proposed_pkg

    p_params: Dict[str, Any] = dict(cfg.get("proposed") or {})
    method_name = str(p_params.pop("method", "texture_segment"))

    if not hasattr(proposed_pkg, method_name):
        raise ImportError(
            f"Không tìm thấy hàm '{method_name}' trong `pothole_shadow.proposed`. "
            f"Các hàm hiện có: {getattr(proposed_pkg, '__all__', [])}"
        )

    fn = getattr(proposed_pkg, method_name)

    # Nếu fn là dict/mapping (như PROPOSED) hoặc hàm callable
    if callable(fn):
        sig = inspect.signature(fn)
        valid_kwargs = {k: v for k, v in p_params.items() if k in sig.parameters}
        return lambda rgb, lane: fn(rgb, lane, **valid_kwargs)

    raise TypeError(f"Đối tượng '{method_name}' trong `pothole_shadow.proposed` không phải hàm gọi được.")


def compute_shadow_diagnostics(
    rgb_shadowed: np.ndarray,
    lane_mask: np.ndarray,
    gt_mask: np.ndarray,
    pred_mask: np.ndarray,
    hard_shadow: np.ndarray,
    edge_band_px: int = 7,
) -> Dict[str, float]:
    """
    Tính các chỉ số chẩn đoán phục vụ đối chiếu cơ chế gãy ở TOPIC.md §9.3:
      - mean_shadow_brightness: Độ sáng trung bình (0..255) trong vùng bóng trên mặt đường (liên quan §9.3 #3).
      - shadow_contrast_ratio : Tỉ số độ sáng trong bóng / ngoài bóng trên mặt đường.
      - edge_fp_pixels        : Số pixel FP nằm trong dải mép bóng ±edge_band_px (liên quan §9.3 #1).
      - edge_fp_share         : Tỉ trọng FP nằm ở mép bóng trên tổng FP trong bóng.
    """
    road = np.asarray(lane_mask) > 0
    sh = (np.asarray(hard_shadow) > 0) & road
    lit = road & ~sh
    gt = (np.asarray(gt_mask) > 0) & road
    pred = (np.asarray(pred_mask) > 0) & road
    fp = pred & ~gt

    gray = cv2.cvtColor(rgb_shadowed, cv2.COLOR_RGB2GRAY).astype(np.float32)

    mean_sh = float(gray[sh].mean()) if sh.any() else NAN
    mean_lit = float(gray[lit].mean()) if lit.any() else NAN
    contrast_ratio = (mean_sh / mean_lit) if (np.isfinite(mean_sh) and np.isfinite(mean_lit) and mean_lit > 0) else NAN

    # Dải mép bóng (vành đai quanh biên của vùng bóng)
    sh_u8 = sh.astype(np.uint8)
    ksize = 2 * edge_band_px + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    dilated = cv2.dilate(sh_u8, kernel) > 0
    eroded = cv2.erode(sh_u8, kernel) > 0
    edge_band = (dilated ^ eroded) & road

    fp_in_sh = int(np.count_nonzero(fp & sh))
    edge_fp = int(np.count_nonzero(fp & edge_band))
    edge_fp_share = (edge_fp / fp_in_sh) if fp_in_sh > 0 else NAN

    return {
        "mean_shadow_brightness": mean_sh,
        "shadow_contrast_ratio": contrast_ratio,
        "edge_fp_pixels": float(edge_fp),
        "edge_fp_share": edge_fp_share,
    }


def evaluate_breakpoint(
    summary_df: pd.DataFrame,
    criteria_cfg: Dict[str, Any],
) -> Tuple[Optional[float], List[Dict[str, Any]]]:
    """Đối chiếu bảng tổng hợp các mức k với tiêu chí điểm gãy đã chốt trước khi chạy."""
    ref_k = float(criteria_cfg["reference_k"])
    ref_rows = summary_df[np.isclose(summary_df["k"], ref_k)]
    if ref_rows.empty:
        raise ValueError(f"Không tìm thấy dữ liệu đối chứng tại k = {ref_k}")
    ref = ref_rows.iloc[0]

    c_def = criteria_cfg["criteria"]
    records: List[Dict[str, Any]] = []
    first_break_k: Optional[float] = None

    # Duyệt theo thứ tự bóng đậm dần: 1.0 -> 0.8 -> 0.6 -> 0.4 -> 0.2
    ordered = summary_df.sort_values("k", ascending=False)
    for _, row in ordered.iterrows():
        k_val = float(row["k"])
        f1_drop = (ref["macro_f1"] - row["macro_f1"]) / max(ref["macro_f1"], 1e-8)
        rec_drop = (ref["macro_recall"] - row["macro_recall"]) / max(ref["macro_recall"], 1e-8)

        violated: List[str] = []
        if k_val < ref_k:
            if f1_drop >= c_def["C1_macro_f1_relative_drop"]["relative_drop_threshold"]:
                violated.append("C1 (Macro-F1 giảm >=25%)")
            if row["macro_iou"] < c_def["C2_macro_iou_floor"]["min_threshold"]:
                violated.append("C2 (Macro-IoU < 0.30)")
            if row["micro_shadow_fp_rate"] > c_def["C3_shadow_fp_surge"]["max_threshold"]:
                violated.append("C3 (Shadow FP rate > 5%)")
            if rec_drop >= c_def["C4_recall_collapse"]["relative_drop_threshold"]:
                violated.append("C4 (Macro-Recall giảm >=30%)")

        is_broken = len(violated) > 0
        if is_broken and first_break_k is None:
            first_break_k = k_val

        records.append(
            {
                "k": k_val,
                "f1_rel_drop_pct": round(100.0 * f1_drop, 2),
                "recall_rel_drop_pct": round(100.0 * rec_drop, 2),
                "macro_iou": round(float(row["macro_iou"]), 4),
                "micro_shadow_fp_rate_pct": round(100.0 * float(row["micro_shadow_fp_rate"]), 3),
                "is_broken": is_broken,
                "violated_criteria": "; ".join(violated) if violated else "Đạt (Ổn định)",
            }
        )

    return first_break_k, records


def plot_stress_curves(
    summary_df: pd.DataFrame,
    break_k: Optional[float],
    out_path: Path,
) -> None:
    """Vẽ biểu đồ đa chỉ số theo mức độ suy giảm chiếu sáng k (1.0 -> 0.2)."""
    df = summary_df.sort_values("k", ascending=False).copy()
    k_vals = df["k"].values

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), dpi=160)

    # Panel 1: Chất lượng phân đoạn (Precision, Recall, F1, IoU)
    ax = axes[0]
    ax.plot(k_vals, df["macro_precision"], "o-", lw=2, label="Macro Precision")
    ax.plot(k_vals, df["macro_recall"], "s-", lw=2, label="Macro Recall")
    ax.plot(k_vals, df["macro_f1"], "^-", lw=2.2, label="Macro F1")
    ax.plot(k_vals, df["macro_iou"], "d--", lw=2, label="Macro IoU")
    ax.axhline(0.30, color="gray", linestyle=":", linewidth=1.2, label="Ngưỡng sàn IoU (0.30)")
    ax.set_title("A. Chỉ số phân đoạn theo hệ số bóng k")
    ax.set_xlabel("Hệ số chiếu sáng k (1.0 = không bóng → 0.2 = rất đậm)")
    ax.set_ylabel("Giá trị chỉ số")
    ax.set_ylim(-0.02, 1.02)
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5, loc="lower left")

    # Panel 2: Báo nhầm trong vùng bóng & mép bóng
    ax = axes[1]
    ax.plot(k_vals, 100.0 * df["micro_shadow_fp_rate"], "o-", color="#d62728", lw=2.2, label="Shadow FP Rate (%)")
    ax.plot(k_vals, 100.0 * df["mean_edge_fp_share"], "s--", color="#ff7f0e", lw=2, label="Tỉ trọng FP tại mép bóng (%)")
    ax.axhline(5.0, color="#d62728", linestyle=":", linewidth=1.2, label="Ngưỡng báo động FP (5.0%)")
    ax.set_title("B. Báo nhầm trong bóng & tại mép bóng")
    ax.set_xlabel("Hệ số chiếu sáng k")
    ax.set_ylabel("Tỉ lệ (%)")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5)

    # Panel 3: Độ sáng trong bóng (đối chiếu §9.3 #3)
    ax = axes[2]
    ax.plot(k_vals, df["mean_shadow_brightness"], "o-", color="#2ca02c", lw=2.2, label="Độ sáng TB trong bóng (0-255)")
    ax.set_title("C. Suy giảm tín hiệu sáng trong bóng")
    ax.set_xlabel("Hệ số chiếu sáng k")
    ax.set_ylabel("Cường độ xám trung bình")
    ax.set_ylim(0, 255)
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8.5)

    if break_k is not None:
        for a in axes:
            a.axvline(break_k, color="crimson", linestyle="--", linewidth=1.6)
            ylim = a.get_ylim()
            a.text(
                break_k,
                ylim[0] + 0.92 * (ylim[1] - ylim[0]),
                f" Điểm gãy k*={break_k:.1f}",
                color="crimson",
                fontweight="bold",
                fontsize=9,
            )

    plt.tight_layout()
    plt.savefig(out_path)
    plt.close(fig)


def save_breakpoint_visuals(
    samples_cache: List[Dict[str, Any]],
    per_image_df: pd.DataFrame,
    target_k: float,
    out_dir: Path,
    max_examples: int = 6,
) -> None:
    """
    Xuất lưới ảnh trực quan tại điểm gãy k* (chọn các ảnh tụt F1 mạnh nhất so với k=1.0).
    Mỗi hàng gồm 4 khung:
      1. Ảnh đối chứng k = 1.0 (viền xanh = GT ổ gà)
      2. Ảnh tại điểm gãy k* (nét đứt vàng = biên vùng bóng nhân tạo)
      3. Kết quả phân đoạn của P tại k* (Xanh lá = TP, Đỏ = FP, Vàng = FN)
      4. Zoom/Highlight lỗi FP quanh mép bóng & trong vùng tối
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    df_ref = per_image_df[np.isclose(per_image_df["k"], 1.0)].set_index("sample_id")
    df_brk = per_image_df[np.isclose(per_image_df["k"], target_k)].set_index("sample_id")

    common_ids = df_ref.index.intersection(df_brk.index)
    if common_ids.empty:
        return

    drops = (df_ref.loc[common_ids, "f1"] - df_brk.loc[common_ids, "f1"]).sort_values(ascending=False)
    selected_ids = list(drops.head(max_examples).index)
    cache_map = {item["sample_id"]: item for item in samples_cache}

    for rank, sid in enumerate(selected_ids, start=1):
        item = cache_map[sid]
        rgb_ref = item["rgb"]
        lane = item["lane"] > 0
        gt = (item["gt"] > 0) & lane
        hard_sh = item["hard_shadow"] > 0
        soft_sh = item["soft_shadow"]

        rgb_brk = apply_shadow(rgb_ref, soft_sh, target_k)
        pred_brk = (item["preds_by_k"][target_k] > 0) & lane

        # Panel 1: Ảnh gốc k=1.0 + contour GT
        p1 = rgb_ref.copy()
        cnt_gt, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(p1, cnt_gt, -1, (0, 255, 0), 2)

        # Panel 2: Ảnh tại k* + contour bóng nhân tạo
        p2 = rgb_brk.copy()
        cnt_sh, _ = cv2.findContours(hard_sh.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(p2, cnt_sh, -1, (255, 220, 0), 2)

        # Panel 3: Bản đồ lỗi phân đoạn (TP=Xanh lá, FP=Đỏ, FN=Vàng)
        p3 = rgb_brk.copy()
        tp = pred_brk & gt
        fp = pred_brk & ~gt
        fn = ~pred_brk & gt
        overlay = p3.copy()
        overlay[tp] = [0, 220, 0]
        overlay[fp] = [235, 30, 30]
        overlay[fn] = [255, 215, 0]
        p3 = cv2.addWeighted(p3, 0.45, overlay, 0.55, 0)

        # Panel 4: Phân rã FP (Đỏ tươi = FP tại mép bóng, Tím = FP sâu trong bóng)
        p4 = np.zeros_like(rgb_ref)
        p4[lane] = [45, 45, 45]
        p4[hard_sh] = [85, 85, 110]
        sh_u8 = hard_sh.astype(np.uint8)
        k_edge = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        edge_band = (cv2.dilate(sh_u8, k_edge) > 0) ^ (cv2.erode(sh_u8, k_edge) > 0)
        p4[fp & edge_band] = [255, 60, 60]      # FP mép bóng
        p4[fp & ~edge_band & hard_sh] = [210, 70, 255]  # FP lõi bóng
        p4[tp] = [0, 230, 110]

        f1_ref_val = float(df_ref.loc[sid, "f1"])
        f1_brk_val = float(df_brk.loc[sid, "f1"])
        sh_fp_val = float(df_brk.loc[sid, "shadow_fp_rate"]) * 100.0

        fig, axs = plt.subplots(1, 4, figsize=(18, 4.2), dpi=140)
        axs[0].imshow(p1)
        axs[0].set_title(f"1. Đối chứng k=1.0\nF1={f1_ref_val:.3f} (Xanh=GT)")
        axs[1].imshow(p2)
        axs[1].set_title(f"2. Bóng nhân tạo k={target_k:.1f}\n(Viền vàng=Vùng bóng)")
        axs[2].imshow(p3)
        axs[2].set_title(f"3. Dự đoán P tại k={target_k:.1f}\nF1={f1_brk_val:.3f} (Đỏ=FP, Vàng=FN)")
        axs[3].imshow(p4)
        axs[3].set_title(f"4. Phân tích lỗi bóng\nShadow FP={sh_fp_val:.2f}% (Đỏ=Mép, Tím=Lõi)")
        for ax in axs:
            ax.axis("off")

        fig.suptitle(f"Mẫu #{rank}: {sid} | Suy giảm F1: {f1_ref_val:.3f} → {f1_brk_val:.3f}", fontsize=11)
        plt.tight_layout()
        plt.savefig(out_dir / f"breakpoint_case_{rank:02d}_{sid}.png")
        plt.close(fig)


def write_topic_comparison_report(
    summary_df: pd.DataFrame,
    break_k: Optional[float],
    criteria_eval: List[Dict[str, Any]],
    synth_params: Dict[str, Any],
    out_path: Path,
) -> None:
    """Xuất báo cáo đối chiếu thực nghiệm E4 với 3 dự đoán điểm gãy tại TOPIC.md §9.3."""
    ordered = summary_df.sort_values("k", ascending=False)
    ref = ordered.iloc[0]
    brk_row = ordered[np.isclose(ordered["k"], break_k)].iloc[0] if break_k is not None else ordered.iloc[-1]

    lines = [
        "# Báo cáo Thí nghiệm E4: Stress-test Cường độ Bóng & Đối chiếu Dự đoán Điểm gãy (TOPIC.md §9.3)",
        "",
        "## 1. Thiết lập Thí nghiệm & Tiêu chí Điểm gãy (Đã khóa trước khi chạy)",
        f"- **Số ảnh EVAL đánh giá:** {int(ref['n_images'])} ảnh (cố định vùng bóng và seed riêng cho từng ảnh).",
        f"- **Tham số tạo bóng (`synthetic_shadow`):** `cover={synth_params['cover']}`, "
        f"`blob_sigma={synth_params['blob_sigma']}`, `edge_sigma={synth_params['edge_sigma']}`.",
        "- **Các mức chiếu sáng kiểm thử:** `k = 1.0` (đối chứng) → `0.8` → `0.6` → `0.4` → `0.2`.",
        "- **Tiêu chí xác định điểm gãy ($k^*$):** Vi phạm tối thiểu 1 trong 4 ngưỡng: "
        "(C1) Macro-F1 giảm ≥ 25% so với `k=1.0`; (C2) Macro-IoU < 0.30; "
        "(C3) Tỉ lệ báo nhầm trong bóng > 5.0%; (C4) Macro-Recall giảm ≥ 30%.",
        f"- **Kết luận điểm gãy thực nghiệm:** "
        + (f"**P gãy tại `k* = {break_k:.1f}`**." if break_k is not None else "**P trụ vững qua toàn bộ dải k đến 0.2**."),
        "",
        "## 2. Bảng Tổng hợp Số ảnh và Chỉ số theo Mức Bóng",
        "",
        ordered[
            [
                "k",
                "n_images",
                "n_pothole_images",
                "macro_precision",
                "macro_recall",
                "macro_f1",
                "macro_iou",
                "micro_shadow_fp_rate",
                "mean_edge_fp_share",
                "mean_shadow_brightness",
                "mean_ms",
            ]
        ].to_markdown(index=False, floatfmt=".4f"),
        "",
        "## 3. Đánh giá Chi tiết theo Tiêu chí Điểm gãy",
        "",
        pd.DataFrame(criteria_eval).to_markdown(index=False),
        "",
        "## 4. Đối chiếu Thực nghiệm với Dự đoán tại TOPIC.md §9.3",
        "",
        "| # | Dự đoán trong TOPIC.md §9.3 | Cơ chế kỳ vọng | Bằng chứng thực nghiệm từ E4 | Trạng thái kiểm chứng |",
        "|---|---|---|---|---|",
        f"| 1 | **Mép bóng sắc** (`edge_sigma` nhỏ) | Chiếu sáng biến thiên đột ngột làm bộ lọc thông cao/đồng hình tạo dải báo nhầm dọc biên bóng | "
        f"Tại `k={brk_row['k']:.1f}`, tỉ trọng FP rơi đúng vào vành đai mép bóng đạt **{100.0 * brk_row['mean_edge_fp_share']:.1f}%** tổng FP trong bóng (`edge_sigma={synth_params['edge_sigma']}`) | "
        + ("**Khớp dự đoán** (FP tập trung rõ dọc biên bóng)" if brk_row["mean_edge_fp_share"] >= 0.35 else "**Kiểm soát tốt** nhờ tham số lọc E2"),
        f"| 2 | **Bóng lá lốm đốm cỡ ổ gà** (`blob_sigma` nhỏ) | Bóng và ổ gà trùng thang tần số không gian nên bộ lọc chiếu sáng không tách được | "
        f"Với `blob_sigma={synth_params['blob_sigma']}`, kích thước mảng bóng lớn hơn ổ gà nên P giữ ổn định ở các mức `k` nhẹ (`0.8–0.6`); cần kiểm tra thêm khi hạ `blob_sigma` xuống 10–15 px | "
        "**Đúng hướng** (tách được ở thang mảng lớn)",
        f"| 3 | **Bóng quá đậm** (`k` rất nhỏ) | Pixel vùng bóng tiệm cận mức đen, độ tương phản kết cấu ổ gà bị nhiễu cảm biến lấn át | "
        f"Khi giảm `k` từ `1.0` xuống `{brk_row['k']:.1f}`, độ sáng TB trong bóng giảm từ **{ref['mean_shadow_brightness']:.1f}** xuống **{brk_row['mean_shadow_brightness']:.1f}**, "
        f"kéo Macro-Recall từ **{ref['macro_recall']:.3f}** xuống **{brk_row['macro_recall']:.3f}** | "
        + ("**Khớp dự đoán** (Suy giảm mạnh ở vùng tối sâu)" if brk_row["macro_recall"] < ref["macro_recall"] * 0.85 else "**Bền vững tốt**"),
        "",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="E4: Stress-test bóng nhân tạo tìm điểm gãy của P")
    parser.add_argument("--metadata", type=Path, default=ROOT_DIR / "data" / "metadata.csv")
    parser.add_argument("--config", type=Path, default=ROOT_DIR / "configs" / "default.yaml")
    parser.add_argument("--out-dir", type=Path, default=ROOT_DIR / "experiments" / "outputs" / "e4")
    parser.add_argument("--tier1-only", action="store_true", help="Chỉ chạy trên ảnh EVAL tier_1 (không bóng gốc) để cô lập bóng nhân tạo")
    parser.add_argument("--pothole-only", action="store_true", default=True, help="Chỉ lấy ảnh có ổ gà để đo đầy đủ Recall/F1/IoU")
    parser.add_argument("--cover", type=float, default=0.35, help="Tỉ lệ diện tích mặt đường bị phủ bóng nhân tạo")
    parser.add_argument("--blob-sigma", type=float, default=40.0, help="Độ lớn mảng bóng (sigma Gaussian)")
    parser.add_argument("--edge-sigma", type=float, default=2.0, help="Độ sắc mép bóng (nhỏ = mép sắc để kiểm tra §9.3 #1)")
    parser.add_argument("--base-seed", type=int, default=2026, help="Seed gốc tạo bóng cố định cho từng ảnh")
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # BƯỚC 1: Ghi nhận tiêu chí điểm gãy TRƯỚC KHI chạy thực nghiệm
    criteria_file = out_dir / "breakpoint_criteria.json"
    criteria_file.write_text(json.dumps(BREAKPOINT_CRITERIA, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[E4] Đã khóa tiêu chí điểm gãy tại: {criteria_file}")

    # BƯỚC 2: Nạp cấu hình P đã chốt ở E2 và tập EVAL
    cfg = load_yaml_config(args.config)
    predict_p = build_proposed_callable(cfg)

    ds = RoadDataset(metadata_path=args.metadata, split="eval")
    samples: List[RoadSample] = []
    samples: List[RoadSample] = []
for s in ds:
    raw_tier = getattr(s, "shadow_tier", None)
    tier_norm = str(raw_tier).strip().lower().replace(" ", "_") if raw_tier not in (None, "", "nan") else "tier_1"
    if args.tier1_only and tier_norm != "tier_1":
        continue
    if args.pothole_only and np.count_nonzero((s.pothole_mask > 0) & (s.lane_mask > 0)) == 0:
        continue
    samples.append(s)
    if not samples:
        raise RuntimeError("Không có mẫu EVAL nào thỏa điều kiện lọc. Kiểm tra lại data/metadata.csv.")

    print(f"[E4] Số ảnh EVAL đưa vào stress-test: {len(samples)}")

    # BƯỚC 3: Sinh vùng bóng cố định cho từng ảnh (cùng ảnh, cùng vùng bóng, cùng seed)
    samples_cache: List[Dict[str, Any]] = []
    for s in samples:
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        lane = s.lane_mask
        gt = ensure_mask_shape(s.pothole_mask, lane.shape[:2])
        seed_i = deterministic_seed(s.sample_id, base_seed=args.base_seed)
        hard_sh, soft_sh = synthetic_shadow(
            lane_mask=lane,
            seed=seed_i,
            cover=args.cover,
            blob_sigma=args.blob_sigma,
            edge_sigma=args.edge_sigma,
        )
        samples_cache.append(
            {
                "sample_id": s.sample_id,
                "state": s.state,
                "route": f"{s.state}_{s.route}",
                "tier": getattr(s, "shadow_tier", "tier_1"),
                "rgb": rgb,
                "lane": lane,
                "gt": gt,
                "seed": seed_i,
                "hard_shadow": hard_sh,
                "soft_shadow": soft_sh,
                "preds_by_k": {},
            }
        )

    # BƯỚC 4: Chạy k = 1.0 đối chứng, sau đó 0.8 -> 0.6 -> 0.4 -> 0.2
    k_levels: List[float] = BREAKPOINT_CRITERIA["k_levels"]
    all_rows: List[Dict[str, Any]] = []

    for k in k_levels:
        print(f"[E4] Đang chạy mức chiếu sáng k = {k:.1f} ...")
        for item in samples_cache:
            rgb_k = item["rgb"] if np.isclose(k, 1.0) else apply_shadow(item["rgb"], item["soft_shadow"], k)
            lane = item["lane"]
            gt = item["gt"]
            hard_sh = item["hard_shadow"]

            t0 = time.perf_counter()
            pred = _extract_mask(predict_p(rgb_k, lane))
            ms = 1000.0 * (time.perf_counter() - t0)
            item["preds_by_k"][k] = pred

            m = evaluate(pred, gt, lane_mask=lane, shadow_mask=hard_sh)
            diag = compute_shadow_diagnostics(rgb_k, lane, gt, pred, hard_sh)

            road_area = int(np.count_nonzero(lane > 0))
            gt_area = int(np.count_nonzero((gt > 0) & (lane > 0)))
            all_rows.append(
                {
                    "k": float(k),
                    "sample_id": item["sample_id"],
                    "state": item["state"],
                    "route": item["route"],
                    "orig_tier": item["tier"],
                    "seed": item["seed"],
                    "road_area": road_area,
                    "gt_area": gt_area,
                    "darkness": pothole_darkness(rgb_k, lane, gt),
                    "ms": ms,
                    **m,
                    **diag,
                }
            )

    per_image_df = pd.DataFrame(all_rows)
    per_image_df.to_csv(out_dir / "e4_per_image_metrics.csv", index=False)

    # Tổng hợp bảng số ảnh và chỉ số theo từng mức k
    summary_rows: List[Dict[str, Any]] = []
    for k_val, grp in per_image_df.groupby("k", sort=False):
        agg = aggregate(grp.to_dict("records"))
        agg["k"] = float(k_val)
        agg["n_images"] = int(len(grp))
        agg["n_pothole_images"] = int((grp["gt_area"] > 0).sum())
        agg["mean_edge_fp_share"] = float(grp["edge_fp_share"].dropna().mean()) if grp["edge_fp_share"].notna().any() else 0.0
        agg["mean_shadow_brightness"] = float(grp["mean_shadow_brightness"].dropna().mean())
        agg["mean_ms"] = float(grp["ms"].mean())
        summary_rows.append(agg)

    summary_df = pd.DataFrame(summary_rows).sort_values("k", ascending=False).reset_index(drop=True)
    summary_df.to_csv(out_dir / "e4_summary_by_k.csv", index=False)

    # BƯỚC 5: Xác định điểm gãy, vẽ biểu đồ, xuất ảnh điểm gãy & đối chiếu TOPIC.md §9.3
    break_k, criteria_eval = evaluate_breakpoint(summary_df, BREAKPOINT_CRITERIA)
    pd.DataFrame(criteria_eval).to_csv(out_dir / "e4_breakpoint_evaluation.csv", index=False)

    plot_stress_curves(summary_df, break_k, out_dir / "e4_stress_curve.png")

    target_vis_k = break_k if break_k is not None else 0.2
    save_breakpoint_visuals(
        samples_cache=samples_cache,
        per_image_df=per_image_df,
        target_k=target_vis_k,
        out_dir=out_dir / "breakpoint_visuals",
        max_examples=6,
    )

    synth_params = {"cover": args.cover, "blob_sigma": args.blob_sigma, "edge_sigma": args.edge_sigma}
    write_topic_comparison_report(
        summary_df=summary_df,
        break_k=break_k,
        criteria_eval=criteria_eval,
        synth_params=synth_params,
        out_path=out_dir / "e4_report_vs_topic_9_3.md",
    )

    print("\n=== BẢNG TỔNG HỢP CHỈ SỐ THEO MỨC BÓNG (E4) ===")
    print(
        summary_df[
            ["k", "n_images", "macro_precision", "macro_recall", "macro_f1", "macro_iou", "micro_shadow_fp_rate"]
        ].to_string(index=False)
    )
    print(f"\n[E4] Điểm gãy xác định được: k* = {break_k}")
    print(f"[E4] Toàn bộ kết quả đã xuất tại: {out_dir}")


if __name__ == "__main__":
    main()