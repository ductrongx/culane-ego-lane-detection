"""H-D1 — so ngưỡng tuyệt đối / tương đối / kép (median k=15): chọn trên TUNE, chấm trên 3 tập TEST."""
import sys
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
for sub in ["otsu_forced_split", "median_retinex", "illum_fixed_thr"]:
    sys.path.insert(0, str(HERE.parents[2] / sub / "code"))
from run_otsu import load_sets  # noqa: E402
from run_median import make_shadow  # noqa: E402
from run_fixed import f1, sigma_w  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.core import apply_shadow
from pothole_shadow.core.postprocess import postprocess
from pothole_shadow.proposed import row_relative, texture_segment

OUT = HERE.parents[1] / "results"
KW = {"illum": "median", "median_k": 15}
COMBOS = [(r, t) for r in [None, 1.5, 2.0, 2.5, 3.0] for t in [0.0, .03, .04, .05, .06, .07, .08, .09, .10]
          if not (r is None and t == 0.0)]


def family(r, t) -> str:
    """Tên họ ngưỡng của một tổ hợp (r, t)."""
    return "fixed" if r is None else ("rel" if t == 0.0 else "dual")


def predict(sw, rel, road, r, t) -> np.ndarray:
    """Mặt nạ sau hậu xử lý: (rel > r nếu có r) AND (σ_W > t nếu t > 0)."""
    raw = road.copy()
    if r is not None:
        raw &= rel > r
    if t > 0:
        raw &= sw > t
    return postprocess(raw, road)


def run(samples, combos, shadows=None) -> pd.DataFrame:
    """Đếm micro TP/FP/FN + số ảnh không ổ gà còn sạch cho mỗi tổ hợp trên một danh sách mẫu."""
    acc = {c: np.zeros(5) for c in combos}            # tp, fp, fn, n_nopot, n_clean
    for i, s in enumerate(samples):
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        if shadows is not None:
            k, _, soft = shadows(s, i)
            rgb = apply_shadow(rgb, soft, k)
        sw, road = sigma_w(rgb, s.lane_mask, KW)
        rel = row_relative(sw, road)
        g = (s.pothole_mask > 0) & road
        for c in combos:
            p = predict(sw, rel, road, *c)
            tp, fp = int((p & g).sum()), int((p & ~g).sum())
            acc[c] += [tp, fp, int((~p & g).sum()), not g.any(), (not g.any()) and fp == 0]
    rows = []
    for (r, t), (tp, fp, fn, nn, nc) in acc.items():
        rows.append({"family": family(r, t), "r": r, "t": t, "precision": tp / max(tp + fp, 1),
                     "recall": tp / max(tp + fn, 1), "f1": f1(tp, fp, fn), "clean_pct": 100 * nc / nn if nn else np.nan})
    return pd.DataFrame(rows)


def main() -> None:
    """TUNE → chọn mỗi họ → TEST (A) dev trộn, (B) dev + bóng edge4, (C) extra bóng thật."""
    OUT.mkdir(parents=True, exist_ok=True)
    tune_set, test_set = load_sets()
    g = run(tune_set, COMBOS)
    g.to_csv(OUT / "tune_grid.csv", index=False)
    best = g.sort_values("f1", ascending=False).groupby("family").head(1)
    print("Chọn trên TUNE:\n", best[["family", "r", "t", "f1", "clean_pct"]].round(3).to_string(index=False))
    chosen = [(None if pd.isna(r) else r, t) for r, t in zip(best["r"], best["t"])]

    # kiểm tra: đường đếm nhanh khớp texture_segment
    s0 = test_set[0]; r0, t0 = [c for c in chosen if family(*c) == "dual"][0]
    rgb0 = cv2.cvtColor(s0.image_bgr, cv2.COLOR_BGR2RGB)
    sw0, road0 = sigma_w(rgb0, s0.lane_mask, KW)
    assert np.array_equal(predict(sw0, row_relative(sw0, road0), road0, r0, t0),
                          texture_segment(rgb0, s0.lane_mask, win=31, rel_thr=r0, fixed_thr=t0, **KW))

    ds = RoadDataset(split="dev", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    pot = [ds[i] for i in range(0, len(ds), 4)]
    ex = [s for s in RoadDataset(split="extra", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
          if s.shadow_mask is not None]
    tests = {
        "A_dev_mixed_noshadow": run(test_set, chosen),
        "B_dev_edge4": run(pot, chosen, shadows=lambda s, i: make_shadow(s, i, "edge4")),
        "C_extra_tier1": run([s for s in ex if s.shadow_tier == "tier_1"], chosen),
        "C_extra_tier2+3": run([s for s in ex if s.shadow_tier != "tier_1"], chosen),
    }
    allres = pd.concat([d.assign(test=k) for k, d in tests.items()])
    allres.to_csv(OUT / "test_summary.csv", index=False)
    for k, d in tests.items():
        print(f"\n{k}"); print(d[["family", "r", "t", "precision", "recall", "f1", "clean_pct"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
