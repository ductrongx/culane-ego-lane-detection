"""S-3 — bóng lá (dapple): so P_row với các cách trộn hàng/cột, và kiểm cơ chế 'trung vị hàng bị nhiễm'."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.evaluation.metrics import confusion, scores_from_counts

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "p_neighborhood" / "code"))
from run_synthetic import make_shadow, shade_sample  # noqa: E402
from run_compare import predict_all, roughness_map  # noqa: E402

KS = [1.0, 0.6, 0.4]
SHOW = ["B2", "P_row", "P_col", "P_cross", "P_and", "P_or"]
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def line_medians(sw, road, axis):
    """Trung vị σ_W trên mặt đường của từng hàng (axis=1) hoặc từng cột (axis=0); NaN nếu < 20 pixel."""
    lines = sw if axis == 1 else sw.T
    mask = road if axis == 1 else road.T
    return np.array([np.median(v[m]) if m.sum() >= 20 else np.nan for v, m in zip(lines, mask)])


def evaluate_image(s, i):
    """Mỗi k: chạy mọi phương pháp trên ảnh phủ bóng lá; đếm TP/FP/FN, tô nhầm trong bóng, và độ phồng trung vị hàng/cột."""
    hard, soft = make_shadow(s, i, "dapple")
    road = s.lane_mask > 0
    base_sw, _ = roughness_map(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), s.lane_mask)
    base_row, base_col = line_medians(base_sw, road, 1), line_medians(base_sw, road, 0)
    rows = []
    for k in KS:
        shaded = shade_sample(s, hard, soft, k)
        rgb = cv2.cvtColor(shaded.image_bgr, cv2.COLOR_BGR2RGB)
        sw, _ = roughness_map(rgb, s.lane_mask)
        inflation = {"row_median_inflation": np.nanmedian(line_medians(sw, road, 1) / base_row),
                     "col_median_inflation": np.nanmedian(line_medians(sw, road, 0) / base_col)}
        for name, pred in predict_all(rgb, s.lane_mask).items():
            if name not in SHOW:
                continue
            cm = confusion(pred, s.pothole_mask, s.lane_mask)
            rows.append({"idx": i, "k": k, "method": name, "tp": cm["tp"], "fp": cm["fp"], "fn": cm["fn"],
                         "fp_in_shadow": int((pred & hard & road & ~(s.pothole_mask > 0)).sum()),
                         "road_px": int(road.sum()), **inflation})
    return rows


def summarize(per):
    """Gộp theo (phương pháp, k): micro P/R/F1, % mặt đường tô nhầm trong bóng, độ phồng trung vị (trung vị theo ảnh)."""
    out = []
    for (name, k), g in per.groupby(["method", "k"], sort=False):
        sc = scores_from_counts(g.tp.sum(), g.fp.sum(), g.fn.sum())
        out.append({"method": name, "k": k, "precision": sc["precision"], "recall": sc["recall"], "f1": sc["f1"],
                    "shadow_fp_road_pct": 100.0 * g.fp_in_shadow.sum() / g.road_px.sum(),
                    "row_median_inflation": g.row_median_inflation.median(),
                    "col_median_inflation": g.col_median_inflation.median()})
    return pd.DataFrame(out)


if __name__ == "__main__":
    ds = RoadDataset(split="dev", only_potholes=True)
    base = [ds[i] for i in range(0, len(ds), 4)]       # cùng 99 ảnh và cùng seed bóng lá với S-1
    per = pd.DataFrame([r for i, s in enumerate(base) for r in evaluate_image(s, i)])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT_DIR / "dapple_mix_per_image.csv", index=False)
    summary = summarize(per)
    summary.to_csv(OUT_DIR / "dapple_mix_summary.csv", index=False)
    pd.set_option("display.width", 200)
    for metric in ["f1", "precision", "recall", "shadow_fp_road_pct"]:
        print(f"\n== {metric}")
        print(summary.pivot(index="k", columns="method", values=metric)[SHOW].sort_index(ascending=False).round(3))
    print("\n== độ phồng trung vị σ_W (so với không bóng)")
    print(summary[summary.method == "P_row"][["k", "row_median_inflation", "col_median_inflation"]].round(2).to_string(index=False))
