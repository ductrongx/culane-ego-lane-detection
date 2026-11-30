"""
Bộ khung chạy đánh giá chung (Evaluation Runner) cho các thí nghiệm E1, E2, E3, E4.

Mọi hàm phân đoạn (Baseline hoặc Phương pháp đề xuất P) chỉ cần tuân theo giao diện:
    pred = fn(image_rgb, lane_mask)   # trả về mask bool (H, W) hoặc SegResult
là có thể chạy trực tiếp qua `evaluate_methods` để đảm bảo so sánh công bằng trên cùng
dữ liệu, cùng thước đo và cùng quy trình tổng hợp theo tầng.
"""
import time
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

import cv2
import numpy as np
import pandas as pd

from ..dataset import RoadSample
from .metrics import NAN, aggregate, evaluate

SegCallable = Callable[..., Union[np.ndarray, object]]
MethodParams = Mapping[str, Mapping[str, Mapping[str, object]]]


def ensure_mask_shape(
    mask: Optional[np.ndarray],
    target_shape: Tuple[int, int],
) -> Optional[np.ndarray]:
    """Đảm bảo mặt nạ 2-D khớp kích thước (H, W) mục tiêu bằng INTER_NEAREST."""
    if mask is None:
        return None
    if mask.shape[:2] != target_shape:
        return cv2.resize(
            mask.astype(np.uint8),
            (target_shape[1], target_shape[0]),
            interpolation=cv2.INTER_NEAREST,
        )
    return mask


def pothole_darkness(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    pothole_mask: np.ndarray,
    blur_ksize: int = 5,
) -> float:
    """
    Đo độ tối tương đối của ổ gà so với mặt đường lành xung quanh:
        darkness = median(gray[pothole ∧ lane]) / median(gray[lane ∧ ¬pothole])
    Giá trị < 1.0: ổ gà tối hơn mặt đường; <= 0.9: ổ gà tối rõ; > 1.0: ổ gà sáng hơn (lộ đá dăm).
    """
    lane = np.asarray(lane_mask) > 0
    pot = (np.asarray(pothole_mask) > 0) & lane
    healthy = lane & ~pot
    if not pot.any() or not healthy.any():
        return NAN
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    if blur_ksize > 1:
        gray = cv2.GaussianBlur(gray, (blur_ksize, blur_ksize), 0)
    med_healthy = float(np.median(gray[healthy]))
    if med_healthy <= 0:
        return NAN
    return float(np.median(gray[pot]) / med_healthy)


def _extract_mask(output: Union[np.ndarray, object]) -> np.ndarray:
    """Chấp nhận cả np.ndarray trực tiếp lẫn SegResult có thuộc tính `.mask`."""
    return output.mask if hasattr(output, "mask") else output


def evaluate_methods(
    dataset: Iterable[RoadSample],
    methods: Mapping[str, SegCallable],
    iou_thr: float = 0.5,
    boundary_tol: float = 2.0,
    dark_thr: float = 0.9,
    *,
    method_params: MethodParams | None = None,
) -> pd.DataFrame:
    """
    Chạy đánh giá 1 nhóm thuật toán trên 1 tập dữ liệu RoadSample.
    method_params[method_name][sample_id] cung cấp tham số riêng theo ảnh.

    Trả về DataFrame dạng 1 dòng = 1 cặp (ảnh, phương pháp), gồm đầy đủ:
      - Thông tin mẫu: sample_id, state, route, split, tier, shadow_ratio_percent,
        shadow_overlaps_pothole, road_area, pothole_area, darkness, is_dark_pothole.
      - Metric từ `evaluate(...)`: tp/fp/fn/tn, precision, recall, f1, iou, mcc,
        obj_precision, obj_recall, boundary_f1, hd95, damage_*, shadow_fp_rate.
      - Chỉ số chẩn đoán bổ sung:
          * shadow_fp_road_pct: 100 * fp_in_shadow / road_area (% mặt đường bị báo nhầm do bóng)
          * fp_in_shadow_share: fp_in_shadow / fp (tỉ trọng lỗi FP rơi vào vùng bóng)
          * ms: thời gian chạy mỗi ảnh (mili-giây).
    """
    rows: List[Dict[str, object]] = []
    params_by_method = method_params or {}

    for idx, sample in enumerate(dataset):
        rgb = cv2.cvtColor(sample.image_bgr, cv2.COLOR_BGR2RGB)
        lane = sample.lane_mask
        gt = sample.pothole_mask
        shadow = ensure_mask_shape(sample.shadow_mask, lane.shape[:2])

        road_area = int(np.count_nonzero(lane > 0))
        gt_in_road = int(np.count_nonzero((gt > 0) & (lane > 0)))
        darkness = pothole_darkness(rgb, lane, gt)
        tier = sample.shadow_tier if sample.shadow_tier else "tier_1"

        base_meta = {
            "idx": idx,
            "sample_id": sample.sample_id,
            "state": sample.state,
            "route": f"{sample.state}_{sample.route}",
            "split": sample.split,
            "tier": tier,
            "shadow_ratio_percent": float(sample.shadow_ratio_percent),
            "shadow_overlaps_pothole": bool(sample.shadow_overlaps_pothole),
            "road_area": road_area,
            "gt_area": gt_in_road,
            "darkness": darkness,
            "is_dark_pothole": bool(np.isfinite(darkness) and darkness <= dark_thr),
        }

        for method_name, fn in methods.items():
            params = params_by_method.get(method_name, {}).get(sample.sample_id, {})
            t0 = time.perf_counter()
            pred = _extract_mask(fn(rgb, lane, **params))
            ms = 1000.0 * (time.perf_counter() - t0)

            m = evaluate(
                pred,
                gt,
                lane_mask=lane,
                shadow_mask=shadow,
                iou_thr=iou_thr,
                boundary_tol=boundary_tol,
            )

            fp_in_sh = float(m.get("fp_in_shadow", 0.0))
            fp_total = float(m.get("fp", 0.0))
            shadow_fp_road_pct = (100.0 * fp_in_sh / road_area) if road_area > 0 else NAN
            fp_in_shadow_share = (fp_in_sh / fp_total) if fp_total > 0 else NAN

            rows.append(
                {
                    **base_meta,
                    "method": method_name,
                    "ms": ms,
                    **m,
                    "shadow_fp_road_pct": shadow_fp_road_pct,
                    "fp_in_shadow_share": fp_in_shadow_share,
                }
            )

    return pd.DataFrame(rows)


def summarize_by_group(
    df: pd.DataFrame,
    group_cols: Sequence[str] = ("method", "tier"),
) -> pd.DataFrame:
    """
    Tổng hợp bảng chỉ số micro & macro theo nhóm (mặc định: phương pháp × tầng bóng).
    Bổ sung thêm:
      - micro_shadow_fp_road_pct : 100 * sum(fp_in_shadow) / sum(road_area)
      - micro_fp_in_shadow_share : sum(fp_in_shadow) / sum(fp)
      - mean_ms                  : thời gian xử lý trung bình (ms/ảnh).
    """
    if df.empty:
        return pd.DataFrame()

    out_rows: List[Dict[str, object]] = []
    group_list = list(group_cols)

    for keys, grp in df.groupby(group_list, sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        key_dict = dict(zip(group_list, keys))

        agg = aggregate(grp.to_dict("records"))
        total_road = float(grp["road_area"].sum()) if "road_area" in grp else 0.0
        total_fp = float(grp["fp"].sum()) if "fp" in grp else 0.0
        total_fp_sh = float(grp["fp_in_shadow"].fillna(0).sum()) if "fp_in_shadow" in grp else 0.0

        agg["micro_shadow_fp_road_pct"] = (100.0 * total_fp_sh / total_road) if total_road > 0 else NAN
        agg["micro_fp_in_shadow_share"] = (total_fp_sh / total_fp) if total_fp > 0 else NAN
        agg["mean_ms"] = float(grp["ms"].mean()) if "ms" in grp else NAN

        out_rows.append({**key_dict, **agg})

    return pd.DataFrame(out_rows)
