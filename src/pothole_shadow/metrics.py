"""
Metric đánh giá phân đoạn ổ gà (TOPIC.md §6).

Quy ước:
  - Mọi metric pixel tính TRONG vùng mặt đường (lane_mask). Pixel ngoài mặt đường bị bỏ qua.
  - Tỉ số không xác định (0/0) trả về NaN, KHÔNG gán 0 hay 1 — ví dụ precision khi
    không dự đoán pixel nào. Khi gộp nhiều ảnh dùng `aggregate`:
      * micro: cộng TP/FP/FN của mọi ảnh rồi mới chia (metric chính, ổn định),
      * macro: trung bình metric từng ảnh, bỏ NaN.
"""
from typing import Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np

from .postprocess import as_bool


def _ratio(num: float, den: float) -> float:
    return float(num) / float(den) if den > 0 else float("nan")


# ----------------------------------------------------------------------------
# §6.1 Mức pixel
# ----------------------------------------------------------------------------
def confusion(pred: np.ndarray, gt: np.ndarray, valid: Optional[np.ndarray] = None) -> Dict[str, int]:
    """Đếm TP / FP / FN / TN trên các pixel `valid` (mặc định: toàn ảnh)."""
    p, g = as_bool(pred), as_bool(gt)
    v = np.ones_like(p) if valid is None else as_bool(valid)
    tp = int(np.count_nonzero(p & g & v))
    fp = int(np.count_nonzero(p & ~g & v))
    fn = int(np.count_nonzero(~p & g & v))
    tn = int(np.count_nonzero(v)) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def scores_from_counts(tp: float, fp: float, fn: float) -> Dict[str, float]:
    """Precision, Recall, F1, IoU từ TP/FP/FN."""
    return {
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "iou": _ratio(tp, tp + fp + fn),
    }


def pixel_metrics(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> Dict[str, float]:
    """Confusion + Precision/Recall/F1/IoU mức pixel trong vùng mặt đường."""
    c = confusion(pred, gt, lane_mask)
    return {**c, **scores_from_counts(c["tp"], c["fp"], c["fn"])}


# ----------------------------------------------------------------------------
# §6.2 Mức đối tượng
# ----------------------------------------------------------------------------
def components(mask: np.ndarray, min_area: int = 1) -> List[Tuple[int, int, int, int]]:
    """Khung bao (x, y, w, h) của các thành phần liên thông có diện tích >= min_area."""
    m = as_bool(mask).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    return [
        tuple(int(v) for v in stats[i, :4])
        for i in range(1, n)
        if stats[i, cv2.CC_STAT_AREA] >= min_area
    ]


def box_iou(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    iw = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    ih = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = iw * ih
    return _ratio(inter, aw * ah + bw * bh - inter)


def object_metrics(
    pred: np.ndarray,
    gt: np.ndarray,
    lane_mask: Optional[np.ndarray] = None,
    iou_thr: float = 0.5,
    min_gt_area: int = 1,
) -> Dict[str, float]:
    """
    Precision / Recall mức đối tượng: mỗi thành phần liên thông là 1 ổ gà.
    Ghép 1-1 tham lam theo IoU khung bao giảm dần; cặp có IoU >= iou_thr là khớp.
    """
    p, g = as_bool(pred), as_bool(gt)
    if lane_mask is not None:
        lane = as_bool(lane_mask)
        p, g = p & lane, g & lane
    pb, gb = components(p), components(g, min_gt_area)
    pairs = sorted(
        ((box_iou(a, b), i, j) for i, a in enumerate(pb) for j, b in enumerate(gb)),
        reverse=True,
    )
    used_p, used_g, matched = set(), set(), 0
    for iou, i, j in pairs:
        if iou < iou_thr:
            break
        if i in used_p or j in used_g:
            continue
        used_p.add(i)
        used_g.add(j)
        matched += 1
    return {
        "n_pred": len(pb),
        "n_gt": len(gb),
        "n_match": matched,
        "obj_precision": _ratio(matched, len(pb)),
        "obj_recall": _ratio(matched, len(gb)),
    }


# ----------------------------------------------------------------------------
# §6.3 Metric gắn với thách thức C và ứng dụng
# ----------------------------------------------------------------------------
def shadow_fp_rate(
    pred: np.ndarray, gt: np.ndarray, shadow_mask: np.ndarray, lane_mask: Optional[np.ndarray] = None
) -> Dict[str, float]:
    """Tỉ lệ báo nhầm trong bóng = #pixel FP nằm trong bóng / diện tích bóng (trong mặt đường)."""
    p, g, s = as_bool(pred), as_bool(gt), as_bool(shadow_mask)
    if lane_mask is not None:
        s = s & as_bool(lane_mask)
    fp_in = int(np.count_nonzero(p & ~g & s))
    area = int(np.count_nonzero(s))
    return {"fp_in_shadow": fp_in, "shadow_area": area, "shadow_fp_rate": _ratio(fp_in, area)}


def damage_percent(mask: np.ndarray, lane_mask: np.ndarray) -> float:
    """% diện tích mặt đường bị hư hỏng (ổ gà)."""
    lane = as_bool(lane_mask)
    return 100.0 * _ratio(np.count_nonzero(as_bool(mask) & lane), np.count_nonzero(lane))


def evaluate(
    pred: np.ndarray,
    gt: np.ndarray,
    lane_mask: np.ndarray,
    shadow_mask: Optional[np.ndarray] = None,
    iou_thr: float = 0.5,
) -> Dict[str, float]:
    """Toàn bộ metric §6 cho 1 ảnh, trả 1 dict phẳng (tiện đưa vào DataFrame)."""
    out = pixel_metrics(pred, gt, lane_mask)
    out.update(object_metrics(pred, gt, lane_mask, iou_thr))
    dp, dg = damage_percent(pred, lane_mask), damage_percent(gt, lane_mask)
    out.update({"damage_pred": dp, "damage_gt": dg, "damage_abs_err": abs(dp - dg)})
    if shadow_mask is not None:
        out.update(shadow_fp_rate(pred, gt, shadow_mask, lane_mask))
    return out


def aggregate(rows: Iterable[Dict[str, float]]) -> Dict[str, float]:
    """
    Gộp metric nhiều ảnh.
      - micro_*: tính từ tổng TP/FP/FN (và tổng khớp đối tượng / tổng FP trong bóng).
      - macro_*: trung bình metric từng ảnh, bỏ qua NaN.
    """
    rows = list(rows)
    if not rows:
        return {"n_images": 0}
    sums = {k: float(sum(r.get(k, 0) for r in rows))
            for k in ("tp", "fp", "fn", "n_pred", "n_gt", "n_match", "fp_in_shadow", "shadow_area")}
    out = {"n_images": len(rows)}
    out.update({f"micro_{k}": v for k, v in scores_from_counts(sums["tp"], sums["fp"], sums["fn"]).items()})
    out["micro_obj_precision"] = _ratio(sums["n_match"], sums["n_pred"])
    out["micro_obj_recall"] = _ratio(sums["n_match"], sums["n_gt"])
    out["micro_shadow_fp_rate"] = _ratio(sums["fp_in_shadow"], sums["shadow_area"])
    for k in ("precision", "recall", "f1", "iou", "damage_abs_err"):
        vals = np.array([r.get(k, np.nan) for r in rows], dtype=float)
        out[f"macro_{k}"] = float(np.nanmean(vals)) if np.isfinite(vals).any() else float("nan")
    return out
