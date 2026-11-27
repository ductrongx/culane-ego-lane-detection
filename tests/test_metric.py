"""Test cho src/pothole_shadow/metrics.py. Chạy: .venv/bin/python -m pytest tests -q"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pothole_shadow import metrics as M  # noqa: E402


def empty(h=100, w=100):
    return np.zeros((h, w), bool)


def rect(y0, y1, x0, x1, h=100, w=100):
    m = empty(h, w)
    m[y0:y1, x0:x1] = True
    return m


A = rect(10, 30, 10, 30)  # 20x20 = 400 px
LANE = np.ones((100, 100), bool)


# ---------------- pixel ----------------
def test_identical_iou_is_one():
    r = M.pixel_metrics(A, A, LANE)
    assert r["iou"] == r["f1"] == r["precision"] == r["recall"] == 1.0
    assert (r["tp"], r["fp"], r["fn"], r["tn"]) == (400, 0, 0, 9600)


def test_disjoint_iou_is_zero():
    r = M.pixel_metrics(A, rect(60, 80, 60, 80), LANE)
    assert r["iou"] == 0.0 and r["f1"] == 0.0 and r["precision"] == 0.0 and r["recall"] == 0.0


def test_hand_computed_overlap():
    # 2 ô 20x20 lệch (10,10): giao 100, hợp 700
    r = M.pixel_metrics(A, rect(20, 40, 20, 40), LANE)
    assert (r["tp"], r["fp"], r["fn"]) == (100, 300, 300)
    assert r["iou"] == pytest.approx(1 / 7)
    assert r["precision"] == pytest.approx(0.25)
    assert r["recall"] == pytest.approx(0.25)
    assert r["f1"] == pytest.approx(0.25)
    assert M.dice(A, rect(20, 40, 20, 40), LANE) == pytest.approx(0.25)
    assert M.iou(A, rect(20, 40, 20, 40), LANE) == pytest.approx(1 / 7)


def test_lane_restricts_counting():
    lane = rect(0, 100, 0, 20)  # chỉ nửa trái của ô A nằm trong mặt đường
    r = M.pixel_metrics(A, rect(10, 30, 10, 20), lane)
    assert (r["tp"], r["fp"], r["fn"]) == (200, 0, 0)  # cột 10..19 x 20 hàng
    assert r["tn"] == 2000 - 200
    # phần pred nằm ngoài mặt đường không bị tính là FP
    assert M.pixel_metrics(A, empty(), lane)["fp"] == 200


def test_accepts_uint8_0_255():
    a255 = A.astype(np.uint8) * 255
    assert M.pixel_metrics(a255, a255, LANE)["iou"] == 1.0


# ---------------- ca biên: rỗng ----------------
def test_both_empty_is_perfect():
    r = M.pixel_metrics(empty(), empty(), LANE)
    assert r["iou"] == r["f1"] == r["precision"] == r["recall"] == 1.0
    assert M.mcc(empty(), empty(), LANE) == 1.0


def test_pred_empty_gt_not():
    r = M.pixel_metrics(empty(), A, LANE)
    assert math.isnan(r["precision"])  # không báo gì -> precision không xác định
    assert r["recall"] == 0.0 and r["iou"] == 0.0 and r["f1"] == 0.0


def test_gt_empty_pred_not():
    r = M.pixel_metrics(A, empty(), LANE)
    assert r["precision"] == 0.0 and r["iou"] == 0.0
    assert math.isnan(r["recall"])


def test_no_division_by_zero_warnings():
    with np.errstate(all="raise"):
        M.evaluate(empty(), empty(), LANE, rect(0, 10, 0, 10))
        M.evaluate(empty(), A, empty(), None)
        M.evaluate(A, empty(), LANE, empty())


# ---------------- MCC ----------------
def test_mcc_values():
    assert M.mcc(A, A, LANE) == pytest.approx(1.0)
    assert M.mcc(A, ~A, LANE) == pytest.approx(-1.0)
    # tp=100 fp=300 fn=300 tn=9300
    expected = (100 * 9300 - 300 * 300) / math.sqrt(400 * 400 * 9600 * 9600)
    assert M.mcc(A, rect(20, 40, 20, 40), LANE) == pytest.approx(expected)


# ---------------- đối tượng ----------------
def test_object_perfect_and_counts():
    g = rect(10, 20, 10, 20) | rect(50, 60, 50, 60)
    r = M.object_metrics(g, g, LANE)
    assert (r["n_pred"], r["n_gt"], r["n_match"]) == (2, 2, 2)
    assert r["obj_precision"] == r["obj_recall"] == 1.0


def test_object_one_hit_one_miss_one_false_alarm():
    g = rect(10, 20, 10, 20) | rect(50, 60, 50, 60)
    p = rect(10, 20, 10, 20) | rect(80, 90, 80, 90)
    r = M.object_metrics(p, g, LANE)
    assert (r["n_pred"], r["n_gt"], r["n_match"]) == (2, 2, 1)
    assert r["obj_precision"] == 0.5 and r["obj_recall"] == 0.5


def test_object_threshold():
    g = rect(10, 30, 10, 30)
    p = rect(20, 40, 20, 40)  # IoU khung = 1/7
    assert M.object_metrics(p, g, LANE, iou_thr=0.5)["n_match"] == 0
    assert M.object_metrics(p, g, LANE, iou_thr=0.1)["n_match"] == 1


def test_object_merged_prediction_matches_nothing():
    g = rect(10, 20, 10, 20) | rect(10, 20, 22, 32)
    p = rect(10, 20, 10, 32)
    r = M.object_metrics(p, g, LANE)
    assert r["n_pred"] == 1 and r["n_gt"] == 2 and r["n_match"] == 0


def test_object_one_to_one_matching():
    g = rect(10, 20, 10, 20)
    p = rect(10, 20, 10, 20) | rect(10, 20, 11, 21)  # hai cụm dính nhau -> 1 thành phần
    r = M.object_metrics(p, g, LANE, iou_thr=0.3)
    assert r["n_match"] <= 1


def test_object_empty_cases():
    assert M.object_metrics(empty(), empty(), LANE)["obj_precision"] == 1.0
    assert M.object_metrics(empty(), empty(), LANE)["obj_recall"] == 1.0
    r = M.object_metrics(empty(), A, LANE)
    assert math.isnan(r["obj_precision"]) and r["obj_recall"] == 0.0
    r = M.object_metrics(A, empty(), LANE)
    assert r["obj_precision"] == 0.0 and math.isnan(r["obj_recall"])


def test_object_min_pred_area_drops_speckle():
    p = A.copy()
    p[5, 5] = True
    assert M.object_metrics(p, A, LANE)["n_pred"] == 2
    r = M.object_metrics(p, A, LANE, min_pred_area=5)
    assert r["n_pred"] == 1 and r["obj_precision"] == 1.0


def test_object_mask_mode_stricter_than_box():
    # gt hình chữ L, pred phủ cả khung bao -> box IoU cao, mask IoU thấp
    g = empty()
    g[10:30, 10:15] = True
    g[25:30, 10:30] = True
    p = rect(10, 30, 10, 30)
    assert M.object_metrics(p, g, LANE, match="box")["n_match"] == 1
    assert M.object_metrics(p, g, LANE, match="mask")["n_match"] == 0
    assert M.object_metrics(g, g, LANE, match="mask")["n_match"] == 1


def test_box_iou_known():
    assert M.box_iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert M.box_iou((0, 0, 10, 10), (20, 20, 5, 5)) == 0.0
    assert M.box_iou((0, 0, 10, 10), (5, 0, 10, 10)) == pytest.approx(50 / 150)


# ---------------- bóng ----------------
def test_shadow_fp_rate_hand():
    sh = rect(0, 100, 0, 50)  # 5000 px
    r = M.shadow_fp_rate(A, empty(), sh, LANE)  # pred toàn FP, nằm trọn trong bóng
    assert r == {"fp_in_shadow": 400, "shadow_area": 5000, "shadow_fp_rate": pytest.approx(0.08)}


def test_shadow_fp_ignores_true_positive_and_outside():
    sh = rect(0, 100, 0, 50)
    assert M.shadow_fp_rate(A, A, sh, LANE)["shadow_fp_rate"] == 0.0  # trúng ổ gà thật không phải FP
    outside = rect(10, 30, 60, 80)
    assert M.shadow_fp_rate(outside, empty(), sh, LANE)["fp_in_shadow"] == 0


def test_shadow_empty_is_nan():
    assert math.isnan(M.shadow_fp_rate(A, empty(), empty(), LANE)["shadow_fp_rate"])


def test_shadow_clipped_by_lane():
    sh = rect(0, 100, 0, 50)
    lane = rect(0, 100, 0, 25)
    assert M.shadow_fp_rate(empty(), empty(), sh, lane)["shadow_area"] == 2500


# ---------------- % hư hỏng ----------------
def test_damage_percent():
    assert M.damage_percent(A, LANE) == pytest.approx(4.0)
    assert M.damage_percent(A, None) == pytest.approx(4.0)
    assert M.damage_percent(A, rect(0, 100, 0, 20)) == pytest.approx(100 * 200 / 2000)
    assert math.isnan(M.damage_percent(A, empty()))


def test_damage_error():
    assert M.damage_error(A, rect(10, 20, 10, 30), LANE) == pytest.approx(2.0)
    assert M.damage_error(A, A, LANE) == 0.0


# ---------------- viền ----------------
def test_boundary_f1_identical_and_disjoint():
    assert M.boundary_f1(A, A, LANE)["boundary_f1"] == 1.0
    assert M.boundary_f1(A, rect(60, 80, 60, 80), LANE)["boundary_f1"] == 0.0
    assert M.boundary_f1(empty(), empty(), LANE)["boundary_f1"] == 1.0
    assert M.boundary_f1(A, empty(), LANE)["boundary_f1"] == 0.0


def test_boundary_f1_tolerance():
    shifted = rect(10, 30, 11, 31)  # lệch 1 pixel
    assert M.boundary_f1(A, shifted, LANE, tol=2)["boundary_f1"] == pytest.approx(1.0)
    assert M.boundary_f1(A, shifted, LANE, tol=0)["boundary_f1"] < 1.0


def test_hausdorff():
    assert M.hausdorff(A, A, LANE) == 0.0
    assert M.hausdorff(empty(), empty(), LANE) == 0.0
    assert math.isnan(M.hausdorff(A, empty(), LANE))
    # hai ô giống nhau dịch ngang 10px -> HD = 10
    assert M.hausdorff(A, rect(10, 30, 20, 40), LANE) == pytest.approx(10.0)
    # thêm 1 đốm lạc xa: HD tăng mạnh, HD95 bớt nhạy
    p = A | rect(90, 92, 90, 92)
    assert M.hausdorff(p, A, LANE) > 50
    assert M.hausdorff(p, A, LANE, percentile=50) == 0.0


# ---------------- đầu vào & gộp ----------------
def test_shape_mismatch_and_ndim_raise():
    with pytest.raises(ValueError):
        M.pixel_metrics(empty(10, 10), empty(20, 20))
    with pytest.raises(ValueError):
        M.pixel_metrics(np.stack([A] * 3, -1), A)


def test_lane_optional_everywhere():
    r = M.evaluate(A, A)
    assert r["iou"] == 1.0 and r["damage_abs_err"] == 0.0
    assert "shadow_fp_rate" not in r


def test_evaluate_keys_with_shadow():
    r = M.evaluate(A, A, LANE, rect(0, 100, 0, 50))
    for k in ("iou", "mcc", "obj_precision", "boundary_f1", "hd95", "damage_abs_err", "shadow_fp_rate"):
        assert k in r


def test_aggregate_micro_macro():
    r1 = M.evaluate(A, A, LANE)
    r2 = M.evaluate(A, rect(20, 40, 20, 40), LANE)
    agg = M.aggregate([r1, r2])
    assert agg["n_images"] == 2
    assert agg["micro_iou"] == pytest.approx(500 / (500 + 300 + 300))
    assert agg["macro_iou"] == pytest.approx((1 + 1 / 7) / 2)
    assert M.aggregate([]) == {"n_images": 0}


def test_aggregate_macro_skips_nan():
    r1 = M.evaluate(empty(), A, LANE)  # precision NaN
    r2 = M.evaluate(A, A, LANE)
    assert M.aggregate([r1, r2])["macro_precision"] == 1.0
