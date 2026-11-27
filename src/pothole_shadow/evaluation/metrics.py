"""
Metric đánh giá phân đoạn ổ gà (TOPIC.md §6). Chỉ chứa HÀM đo, không chứa pipeline chạy test.

Mọi hàm nhận mặt nạ dự đoán `pred` và mặt nạ nhãn `gt` (bool / 0-1 / 0-255, cùng kích thước H×W),
tùy chọn thêm `lane_mask` (mặt đường) và `shadow_mask` (bóng).

Quy ước chung
  - Có `lane_mask` thì mọi metric chỉ tính TRONG mặt đường; pixel ngoài bị bỏ qua.
    `lane_mask=None` nghĩa là coi cả ảnh là mặt đường.
  - Ảnh không có ổ gà:
      * pred rỗng và gt rỗng  -> dự đoán đúng hoàn toàn: precision = recall = F1 = IoU = 1.
      * gt rỗng, pred khác rỗng -> precision = 0, IoU = 0, recall = NaN (không có gì để tìm).
      * pred rỗng, gt khác rỗng -> recall = 0, IoU = 0, precision = NaN (không báo gì để đánh giá).
  - Tỉ số vẫn không xác định (mẫu số 0) thì trả NaN, KHÔNG gán bừa 0 hay 1, để không làm sai
    số trung bình. `aggregate` bỏ NaN khi lấy macro và cộng dồn đếm khi lấy micro.

Metric bổ sung ngoài TOPIC (lý do chọn)
  - MCC: ổ gà chiếm rất ít pixel nên TN áp đảo; MCC dùng cả 4 ô confusion, không bị TN làm đẹp
    như accuracy, và đối xứng giữa hai lớp.
  - Dice: tương đương F1 pixel, thêm để tiện đối chiếu với các bài báo phân đoạn.
  - Boundary F1: đo độ khít VIỀN trong dung sai `tol` pixel; IoU nhạy với diện tích còn
    ổ gà thật thường mờ viền, nên boundary F1 cho biết dự đoán có bám đúng hình dạng không.
  - Hausdorff (HD / HD95): khoảng cách viền xấu nhất (95% để bớt nhiễu bởi 1 điểm lạc);
    bắt được lỗi "một mảng bóng tô nhầm nằm xa ổ gà" mà IoU gần như không thấy.
"""
from typing import Dict, Iterable, List, Optional, Tuple

import cv2
import numpy as np

from ..core.postprocess import as_bool

NAN = float("nan")


# ----------------------------------------------------------------------------
# Tiện ích
# ----------------------------------------------------------------------------
def _ratio(num: float, den: float) -> float:
    """num / den; NaN khi den <= 0 (tránh chia cho 0)."""
    return float(num) / float(den) if den > 0 else NAN


def _prep(
    pred: np.ndarray,
    gt: np.ndarray,
    lane_mask: Optional[np.ndarray] = None,
    shadow_mask: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, ...]:
    """Chuyển về bool, kiểm tra cùng kích thước 2-D. Trả (pred, gt, lane|None, shadow|None)."""
    arrs = [("pred", pred), ("gt", gt), ("lane_mask", lane_mask), ("shadow_mask", shadow_mask)]
    out, shape = [], None
    for name, a in arrs:
        if a is None:
            out.append(None)
            continue
        b = as_bool(a)
        if b.ndim != 2:
            raise ValueError(f"{name} phải là mặt nạ 2-D (H×W), nhận shape {b.shape}")
        if shape is None:
            shape = b.shape
        elif b.shape != shape:
            raise ValueError(f"{name} có shape {b.shape} khác {shape}")
        out.append(b)
    return tuple(out)


# ----------------------------------------------------------------------------
# §6.1 Mức pixel
# ----------------------------------------------------------------------------
def confusion(pred: np.ndarray, gt: np.ndarray, valid: Optional[np.ndarray] = None) -> Dict[str, int]:
    """
    Đếm TP / FP / FN / TN trên các pixel `valid` (mặc định: toàn ảnh).
        TP = |pred ∧ gt|   FP = |pred ∧ ¬gt|   FN = |¬pred ∧ gt|   TN = |¬pred ∧ ¬gt|
    (đều giới hạn trong `valid`).
    """
    p, g, v, _ = _prep(pred, gt, valid)
    if v is None:
        v = np.ones_like(p)
    tp = int(np.count_nonzero(p & g & v))
    fp = int(np.count_nonzero(p & ~g & v))
    fn = int(np.count_nonzero(~p & g & v))
    tn = int(np.count_nonzero(v)) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def scores_from_counts(tp: float, fp: float, fn: float) -> Dict[str, float]:
    """
    Precision, Recall, F1, IoU từ TP/FP/FN.
        precision = TP / (TP + FP)
        recall    = TP / (TP + FN)
        F1 (=Dice)= 2TP / (2TP + FP + FN)
        IoU       = TP / (TP + FP + FN)
    Cả TP = FP = FN = 0 (cả hai rỗng): trả 1.0 cho cả bốn. Mẫu số 0 còn lại: NaN.
    """
    if tp == 0 and fp == 0 and fn == 0:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "iou": 1.0}
    return {
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "iou": _ratio(tp, tp + fp + fn),
    }


def pixel_metrics(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> Dict[str, float]:
    """Confusion + Precision/Recall/F1/IoU mức pixel trong vùng mặt đường (công thức: scores_from_counts)."""
    c = confusion(pred, gt, lane_mask)
    return {**c, **scores_from_counts(c["tp"], c["fp"], c["fn"])}


def iou(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> float:
    """IoU = |pred ∧ gt| / |pred ∨ gt| trong mặt đường. Cả hai rỗng -> 1.0."""
    c = confusion(pred, gt, lane_mask)
    return scores_from_counts(c["tp"], c["fp"], c["fn"])["iou"]


def dice(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> float:
    """Dice = 2|pred ∧ gt| / (|pred| + |gt|) = F1 pixel. Cả hai rỗng -> 1.0."""
    c = confusion(pred, gt, lane_mask)
    return scores_from_counts(c["tp"], c["fp"], c["fn"])["f1"]


def mcc(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> float:
    """
    Matthews correlation coefficient, trong [-1, 1]:
        MCC = (TP·TN − FP·FN) / sqrt((TP+FP)(TP+FN)(TN+FP)(TN+FN))
    Mẫu số 0: NaN, riêng trường hợp cả hai rỗng trả 1.0.
    """
    c = confusion(pred, gt, lane_mask)
    tp, fp, fn, tn = (float(c[k]) for k in ("tp", "fp", "fn", "tn"))
    if tp == 0 and fp == 0 and fn == 0:
        return 1.0
    den = np.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return float((tp * tn - fp * fn) / den) if den > 0 else NAN


# ----------------------------------------------------------------------------
# §6.2 Mức đối tượng
# ----------------------------------------------------------------------------
def components(mask: np.ndarray, min_area: int = 1) -> List[Tuple[int, int, int, int]]:
    """Khung bao (x, y, w, h) của các thành phần liên thông (8-lân cận) có diện tích >= min_area."""
    m = as_bool(mask).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    return [
        tuple(int(v) for v in stats[i, :4])
        for i in range(1, n)
        if stats[i, cv2.CC_STAT_AREA] >= min_area
    ]


def box_iou(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> float:
    """IoU hai khung (x, y, w, h): giao / (S_a + S_b − giao). Hai khung diện tích 0: NaN."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    iw = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    ih = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = iw * ih
    return _ratio(inter, aw * ah + bw * bh - inter)


def _label_components(mask: np.ndarray, min_area: int) -> np.ndarray:
    """Ảnh nhãn int32: mỗi thành phần liên thông đủ lớn có id 1..K, còn lại 0."""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, np.int32)
    k = 0
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            k += 1
            keep[i] = k
    return keep[lab]


def _mask_iou_pairs(pl: np.ndarray, gl: np.ndarray) -> List[Tuple[float, int, int]]:
    """IoU theo mặt nạ cho mọi cặp (pred i, gt j) có giao > 0. Id 0-based."""
    npred, ngt = int(pl.max()), int(gl.max())
    if npred == 0 or ngt == 0:
        return []
    area_p = np.bincount(pl.ravel(), minlength=npred + 1)
    area_g = np.bincount(gl.ravel(), minlength=ngt + 1)
    both = (pl > 0) & (gl > 0)
    inter = np.bincount(pl[both] * (ngt + 1) + gl[both], minlength=(npred + 1) * (ngt + 1))
    pairs = []
    for idx in np.nonzero(inter)[0]:
        i, j = divmod(int(idx), ngt + 1)
        pairs.append((inter[idx] / (area_p[i] + area_g[j] - inter[idx]), i - 1, j - 1))
    return pairs


def object_metrics(
    pred: np.ndarray,
    gt: np.ndarray,
    lane_mask: Optional[np.ndarray] = None,
    iou_thr: float = 0.5,
    min_gt_area: int = 1,
    min_pred_area: int = 1,
    match: str = "box",
) -> Dict[str, float]:
    """
    Precision / Recall mức đối tượng. Mỗi thành phần liên thông (>= min_*_area pixel) là 1 ổ gà.
    Ghép 1-1 tham lam theo IoU giảm dần; cặp có IoU >= iou_thr là khớp (TP đối tượng).
        obj_precision = n_match / n_pred        obj_recall = n_match / n_gt
    match="box": IoU khung bao (đúng TOPIC §6.2); match="mask": IoU theo pixel của từng vùng (chặt hơn).
    Cả hai không có ổ gà: precision = recall = 1.0; chỉ một bên rỗng: bên mẫu số 0 là NaN.
    """
    if match not in ("box", "mask"):
        raise ValueError("match phải là 'box' hoặc 'mask'")
    p, g, lane, _ = _prep(pred, gt, lane_mask)
    if lane is not None:
        p, g = p & lane, g & lane

    if match == "box":
        pb, gb = components(p, min_pred_area), components(g, min_gt_area)
        n_pred, n_gt = len(pb), len(gb)
        pairs = [(box_iou(a, b), i, j) for i, a in enumerate(pb) for j, b in enumerate(gb)]
    else:
        pl, gl = _label_components(p, min_pred_area), _label_components(g, min_gt_area)
        n_pred, n_gt = int(pl.max()), int(gl.max())
        pairs = _mask_iou_pairs(pl, gl)

    used_p, used_g, matched = set(), set(), 0
    for v, i, j in sorted(pairs, reverse=True):
        if v < iou_thr:
            break
        if i in used_p or j in used_g:
            continue
        used_p.add(i)
        used_g.add(j)
        matched += 1

    if n_pred == 0 and n_gt == 0:
        prec = rec = 1.0
    else:
        prec, rec = _ratio(matched, n_pred), _ratio(matched, n_gt)
    return {"n_pred": n_pred, "n_gt": n_gt, "n_match": matched, "obj_precision": prec, "obj_recall": rec}


# ----------------------------------------------------------------------------
# §6.3 Metric gắn với thách thức C (bóng) và ứng dụng
# ----------------------------------------------------------------------------
def shadow_fp_rate(
    pred: np.ndarray, gt: np.ndarray, shadow_mask: np.ndarray, lane_mask: Optional[np.ndarray] = None
) -> Dict[str, float]:
    """
    Tỉ lệ báo nhầm trong bóng:
        shadow_fp_rate = |pred ∧ ¬gt ∧ shadow ∧ lane| / |shadow ∧ lane|
    Bóng rỗng (mẫu số 0): NaN.
    """
    p, g, lane, s = _prep(pred, gt, lane_mask, shadow_mask)
    if lane is not None:
        s = s & lane
    fp_in = int(np.count_nonzero(p & ~g & s))
    area = int(np.count_nonzero(s))
    return {"fp_in_shadow": fp_in, "shadow_area": area, "shadow_fp_rate": _ratio(fp_in, area)}


def damage_percent(mask: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> float:
    """
    % diện tích mặt đường bị hư hỏng: 100 · |mask ∧ lane| / |lane|.
    lane_mask=None: lấy cả ảnh làm mặt đường. Mặt đường rỗng: NaN.
    """
    m, _, lane, _ = _prep(mask, mask, lane_mask)
    if lane is None:
        lane = np.ones_like(m)
    return 100.0 * _ratio(np.count_nonzero(m & lane), np.count_nonzero(lane))


def damage_error(pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None) -> float:
    """Sai số % hư hỏng: | %hư_hỏng(pred) − %hư_hỏng(gt) | (đơn vị: điểm phần trăm)."""
    return abs(damage_percent(pred, lane_mask) - damage_percent(gt, lane_mask))


# ----------------------------------------------------------------------------
# Metric viền (bổ sung)
# ----------------------------------------------------------------------------
def _boundary(mask: np.ndarray) -> np.ndarray:
    """Viền trong 1 pixel: mask ∧ ¬erode(mask) (nhân 3×3)."""
    m = mask.astype(np.uint8)
    return (m > 0) & (cv2.erode(m, np.ones((3, 3), np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0) == 0)


def _dist_to(boundary: np.ndarray) -> np.ndarray:
    """Khoảng cách Euclid từ mỗi pixel tới pixel viền gần nhất (boundary không rỗng)."""
    return cv2.distanceTransform((~boundary).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)


def boundary_f1(
    pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None, tol: float = 2.0
) -> Dict[str, float]:
    """
    Boundary F1 với dung sai `tol` pixel:
        P_b = #{điểm viền pred cách viền gt <= tol} / |viền pred|
        R_b = #{điểm viền gt cách viền pred <= tol} / |viền gt|
        F1_b = 2·P_b·R_b / (P_b + R_b)
    Cả hai rỗng: 1.0. Một bên rỗng: bên đó không có viền nên P_b/R_b tương ứng NaN, F1_b = 0.
    Mặt nạ được cắt theo lane trước khi lấy viền (rìa mặt đường có thể tạo viền giả).
    """
    p, g, lane, _ = _prep(pred, gt, lane_mask)
    if lane is not None:
        p, g = p & lane, g & lane
    bp, bg = _boundary(p), _boundary(g)
    np_, ng = int(bp.sum()), int(bg.sum())
    if np_ == 0 and ng == 0:
        return {"boundary_precision": 1.0, "boundary_recall": 1.0, "boundary_f1": 1.0}
    if np_ == 0 or ng == 0:
        return {
            "boundary_precision": 0.0 if ng == 0 else NAN,
            "boundary_recall": 0.0 if np_ == 0 else NAN,
            "boundary_f1": 0.0,
        }
    pb_ok = int(np.count_nonzero(_dist_to(bg)[bp] <= tol))
    gb_ok = int(np.count_nonzero(_dist_to(bp)[bg] <= tol))
    prec, rec = pb_ok / np_, gb_ok / ng
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    return {"boundary_precision": prec, "boundary_recall": rec, "boundary_f1": f1}


def hausdorff(
    pred: np.ndarray, gt: np.ndarray, lane_mask: Optional[np.ndarray] = None, percentile: float = 100.0
) -> float:
    """
    Khoảng cách Hausdorff (pixel) giữa viền pred và viền gt:
        HD = max( max_{a∈∂pred} d(a, ∂gt),  max_{b∈∂gt} d(b, ∂pred) )
    percentile=95 cho HD95 (lấy phân vị thay cho max, bền với điểm lạc).
    Cả hai rỗng: 0.0. Chỉ một bên rỗng: NaN (khoảng cách không xác định).
    """
    p, g, lane, _ = _prep(pred, gt, lane_mask)
    if lane is not None:
        p, g = p & lane, g & lane
    bp, bg = _boundary(p), _boundary(g)
    if not bp.any() and not bg.any():
        return 0.0
    if not bp.any() or not bg.any():
        return NAN
    # Hausdorff có hướng: lấy phân vị riêng cho từng chiều rồi max
    d1, d2 = _dist_to(bg)[bp], _dist_to(bp)[bg]
    return float(max(np.percentile(d1, percentile), np.percentile(d2, percentile)))


# ----------------------------------------------------------------------------
# Gộp
# ----------------------------------------------------------------------------
def evaluate(
    pred: np.ndarray,
    gt: np.ndarray,
    lane_mask: Optional[np.ndarray] = None,
    shadow_mask: Optional[np.ndarray] = None,
    iou_thr: float = 0.5,
    boundary_tol: float = 2.0,
) -> Dict[str, float]:
    """Toàn bộ metric cho 1 ảnh, trả 1 dict phẳng (tiện đưa vào DataFrame)."""
    out = pixel_metrics(pred, gt, lane_mask)
    out["mcc"] = mcc(pred, gt, lane_mask)
    out.update(object_metrics(pred, gt, lane_mask, iou_thr))
    out.update(boundary_f1(pred, gt, lane_mask, boundary_tol))
    out["hd95"] = hausdorff(pred, gt, lane_mask, 95.0)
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
    for k in ("precision", "recall", "f1", "iou", "mcc", "boundary_f1", "hd95", "damage_abs_err"):
        vals = np.array([r.get(k, np.nan) for r in rows], dtype=float)
        out[f"macro_{k}"] = float(np.nanmean(vals)) if np.isfinite(vals).any() else NAN
    return out
