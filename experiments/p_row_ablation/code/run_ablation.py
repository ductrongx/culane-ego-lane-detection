"""A-1 — ablation P_row: bỏ từng bước (median, vế tuyệt đối, vế theo hàng, hậu xử lý) trên DEV không bóng và bóng nhân tạo."""
import sys
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import adaptive_local
from pothole_shadow.baselines.baselines import _default_post, _finish, preprocess_gray
from pothole_shadow.evaluation import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import local_std, row_relative, texture_segment

ROOT_EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_EXP / "synthetic_shadow" / "code"))
sys.path.insert(0, str(ROOT_EXP / "b2_tuning" / "code"))
from run_synthetic import make_shadow, shade_sample  # noqa: E402  (cùng bóng và seed với S-1)
from run_grid import load_dev_samples  # noqa: E402  (cùng 393 + 200 ảnh DEV với B2-T, P-N)


def p_row_no_illum(rgb, lane, win=31, rel_thr=2.0, fixed_thr=0.05):
    """
    −ln−median: P_row KHÔNG dùng mô hình I = R·L — σ_W tính thẳng trên độ sáng I.
        ổ gà ⇔ σ_W(I) / median_hàng > rel_thr  VÀ  σ_W(I) > fixed_thr · median(I mặt đường)
    Ngưỡng tuyệt đối quy đổi vì σ(ln I) ≈ σ(I) / I.
    """
    _, blurred, road = preprocess_gray(rgb, lane, 3)
    sw = local_std(blurred.astype(np.float32), road, win)
    scale = float(np.median(blurred[road])) if road.any() else 1.0
    raw = road & (row_relative(sw, road) > rel_thr) & (sw > fixed_thr * scale)
    return _finish(raw, road, _default_post(7, 7, 300), False, {}, {})


FULL = dict(illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05)
METHODS = {
    "empty": lambda rgb, lane: np.zeros(lane.shape[:2], bool),
    "B2": partial(adaptive_local, block_size=75, offset=5),
    "P_row": partial(texture_segment, **FULL),
    "-median": partial(texture_segment, **{**FULL, "illum": "log"}),
    "-abs": partial(texture_segment, **{**FULL, "fixed_thr": None}),
    "-row": partial(texture_segment, **{**FULL, "rel_thr": None}),
    "-post": partial(texture_segment, **FULL, open_ksize=1, close_ksize=1, min_area=0),
    "-ln-median": p_row_no_illum,
}
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def run_dev_mixed():
    """Tập A: 393 ảnh có ổ gà + 200 ảnh không ổ gà, không bóng → bảng tổng theo phương pháp."""
    ds, indices = load_dev_samples()
    per = evaluate_methods((ds[i] for i in indices), METHODS)
    per["has_pothole"] = per["gt_area"] > 0          # gt_area = số pixel ổ gà thật trong mặt đường
    rows = []
    for name in METHODS:
        g = per[per.method == name]
        pot, clean = g[g.has_pothole], g[~g.has_pothole]
        s = summarize_by_group(pot, ("method",)).iloc[0]
        rows.append({"method": name, "precision": s.micro_precision, "recall": s.micro_recall, "f1": s.micro_f1,
                     "damage_err": s.macro_damage_abs_err, "clean_pct": 100.0 * (clean.damage_pred == 0).mean()})
    return per, pd.DataFrame(rows)


def run_synthetic():
    """Tập B: 99 ảnh có ổ gà × {không bóng, soft, sharp, dapple; k=0.4} → F1, độ giữ F1, tô nhầm trong bóng."""
    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]
    frames = []
    for cond in ["none", "soft", "sharp", "dapple"]:
        samples = base if cond == "none" else [shade_sample(s, *make_shadow(s, i, cond), 0.4) for i, s in enumerate(base)]
        df = evaluate_methods(samples, METHODS)
        df["condition"] = cond
        frames.append(df)
    per = pd.concat(frames, ignore_index=True)
    summ = summarize_by_group(per, ("method", "condition"))
    f1 = summ.pivot(index="method", columns="condition", values="micro_f1")
    fp = summ.pivot(index="method", columns="condition", values="micro_shadow_fp_road_pct")
    conds = ["soft", "sharp", "dapple"]
    table = pd.DataFrame({"f1_none": f1["none"],
                          **{f"f1_{c}": f1[c] for c in conds},
                          **{f"keep_{c}": f1[c] / f1["none"] for c in conds},
                          **{f"shadow_fp_{c}": fp[c] for c in conds}}).loc[list(METHODS)]
    return per, table


if __name__ == "__main__":
    # tự kiểm: ảnh phẳng → không tô gì
    flat = np.full((120, 160, 3), 120, np.uint8)
    assert not p_row_no_illum(flat, np.full((120, 160), 255, np.uint8)).any()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 200)
    per_a, table_a = run_dev_mixed()
    per_a.to_csv(OUT_DIR / "dev_mixed_per_image.csv", index=False)
    table_a.to_csv(OUT_DIR / "dev_mixed_summary.csv", index=False)
    print("== A: DEV không bóng (393 có ổ gà + 200 không)\n", table_a.round(3).to_string(index=False))
    per_b, table_b = run_synthetic()
    per_b.to_csv(OUT_DIR / "synthetic_per_image.csv", index=False)
    table_b.to_csv(OUT_DIR / "synthetic_summary.csv")
    print("\n== B: 99 ảnh DEV, bóng nhân tạo k = 0.4\n", table_b.round(3).to_string())
