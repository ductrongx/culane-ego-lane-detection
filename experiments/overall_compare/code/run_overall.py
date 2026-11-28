"""O-1 — chạy B2 / P_goc / P_toiuu trên cùng các tập (dev, bóng giả, extra, EVAL), ghi đếm từng ảnh và bảng tổng."""
import sys
from pathlib import Path

import cv2
import pandas as pd

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
for sub in ["otsu_forced_split", "median_retinex"]:
    sys.path.insert(0, str(HERE.parents[2] / sub / "code"))
from run_otsu import load_sets  # noqa: E402
from run_median import make_shadow  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import adaptive_local
from pothole_shadow.core import apply_shadow
from pothole_shadow.proposed import texture_segment

OUT = HERE.parents[1] / "results"
META = ROOT / "data/metadata_full.csv"
METHODS = {
    "B2": lambda rgb, lane: adaptive_local(rgb, lane),
    "P_goc": lambda rgb, lane: texture_segment(rgb, lane, illum="homomorphic", sigma=3.3, gamma_l=0.5, gamma_h=1.5, win=31),
    "P_toiuu": lambda rgb, lane: texture_segment(rgb, lane, illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05),
}


def count_one(rgb, s, tap: str, group: str) -> list:
    """Chạy mọi cách trên một ảnh; trả các dòng TP/FP/FN (chỉ tính trong mặt đường)."""
    lane = s.lane_mask > 0
    gt = (s.pothole_mask > 0) & lane
    rows = []
    for m, fn in METHODS.items():
        p = (fn(rgb, s.lane_mask) > 0) & lane
        rows.append({"tap": tap, "group": group, "sample_id": s.sample_id, "method": m, "has_pothole": bool(gt.any()),
                     "tp": int((p & gt).sum()), "fp": int((p & ~gt).sum()), "fn": int((~p & gt).sum())})
    return rows


def rgb_of(s):
    """Ảnh RGB của một mẫu."""
    return cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)


def main() -> None:
    """Chạy 4 nhóm tập A–D, lưu per_image.csv và summary.csv."""
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    _, test = load_sets()
    for s in test:
        rows += count_one(rgb_of(s), s, "A_dev_tron_khong_bong", "all")
    print("A xong", flush=True)
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path=META)
    pot = [ds[i] for i in range(0, len(ds), 4)]
    for cond in ["edge4", "edge0", "dapple"]:
        for i, s in enumerate(pot):
            k, _, soft = make_shadow(s, i, cond)
            rows += count_one(apply_shadow(rgb_of(s), soft, k), s, f"B_bong_gia_{cond}", "all")
    print("B xong", flush=True)
    for s in RoadDataset(split="extra", metadata_path=META):
        rows += count_one(rgb_of(s), s, "C_extra_bong_that", "all")
    print("C xong", flush=True)
    ev = RoadDataset(split="eval", metadata_path=META)
    for j in range(len(ev)):
        s = ev[j]
        rows += count_one(rgb_of(s), s, "D_eval", (s.shadow_tier or "tier_1") if bool(ev.df.iloc[j]["has_pothole"]) else "khong_o_ga")
        if j % 200 == 0:
            print("D", j, len(ev), flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "per_image.csv", index=False)
    summarize(df).to_csv(OUT / "summary.csv", index=False)
    print(summarize(df).to_string(index=False))


def micro(d: pd.DataFrame) -> dict:
    """Micro P/R/F1/IoU + % ảnh có ổ gà bắt được + % ảnh không ổ gà sạch."""
    tp, fp, fn = d.tp.sum(), d.fp.sum(), d.fn.sum()
    pot, nopot = d[d.has_pothole], d[~d.has_pothole]
    return {"n_anh": len(d), "precision": tp / max(tp + fp, 1), "recall": tp / max(tp + fn, 1),
            "f1": 2 * tp / max(2 * tp + fp + fn, 1), "iou": tp / max(tp + fp + fn, 1),
            "bat_duoc_pct": 100 * (pot.tp > 0).mean() if len(pot) else None,
            "sach_pct": 100 * (nopot.fp == 0).mean() if len(nopot) else None}


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Bảng tổng: mỗi tập (và mỗi tier của EVAL) × mỗi cách."""
    out = []
    for (tap, m), d in df.groupby(["tap", "method"]):
        out.append({"tap": tap, "nhom": "tat_ca", "method": m, **micro(d)})
        if tap == "D_eval":
            for g in ["tier_1", "tier_2", "tier_3"]:
                out.append({"tap": tap, "nhom": g, "method": m, **micro(d[d.group == g])})
    return pd.DataFrame(out)


if __name__ == "__main__":
    main()
