"""B2-T — quét lưới (block_size b, offset c) của adaptive_local trên DEV, ghi bảng tổng theo cấu hình."""
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines.baselines import adaptive_local
from pothole_shadow.evaluation.metrics import confusion, damage_error, scores_from_counts

B_VALUES = [31, 51, 75, 101, 151, 201]
C_VALUES = [1, 2, 3, 5, 8]
N_NO_POTHOLE = 200
OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def load_dev_samples():
    """Trả danh sách (dataset, chỉ số) gồm mọi ảnh DEV có ổ gà và N_NO_POTHOLE ảnh DEV không ổ gà (seed 0)."""
    ds = RoadDataset(split="dev")
    has_pothole = ds.df["has_pothole"] == True  # noqa: E712
    pothole_idx = ds.df.index[has_pothole].tolist()
    clean_idx = ds.df.index[~has_pothole].to_series().sample(N_NO_POTHOLE, random_state=0).tolist()
    return ds, pothole_idx + clean_idx


def evaluate_one_image(idx):
    """Chạy mọi cấu hình (b, c) trên một ảnh; trả list dict đếm TP/FP/FN, sai số % hư hỏng, có tô gì không."""
    s = DATASET[idx]
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    has_pothole = bool(s.pothole_mask.any())
    configs = [("empty", 0, 0)] + [("B2", b, c) for b, c in product(B_VALUES, C_VALUES)]
    rows = []
    for name, b, c in configs:
        pred = np.zeros(s.lane_mask.shape, bool) if name == "empty" else adaptive_local(rgb, s.lane_mask, block_size=b, offset=c)
        cm = confusion(pred, s.pothole_mask, s.lane_mask)
        road_px = max(int((s.lane_mask > 0).sum()), 1)
        rows.append({
            "method": name, "b": b, "c": c, "has_pothole": has_pothole,
            "tp": cm["tp"], "fp": cm["fp"], "fn": cm["fn"],
            "damage_err": damage_error(pred, s.pothole_mask, s.lane_mask),
            "pred_empty": not bool((pred & (s.lane_mask > 0)).any()),
            "fp_road_pct": 100.0 * cm["fp"] / road_px,
        })
    return rows


def summarize(per_image: pd.DataFrame) -> pd.DataFrame:
    """Gộp theo cấu hình: micro P/R/F1/IoU và sai số hư hỏng trên ảnh có ổ gà; % ảnh sạch trên ảnh không ổ gà."""
    out = []
    for (name, b, c), g in per_image.groupby(["method", "b", "c"]):
        pot, clean = g[g.has_pothole], g[~g.has_pothole]
        scores = scores_from_counts(pot.tp.sum(), pot.fp.sum(), pot.fn.sum())
        out.append({
            "method": name, "b": b, "c": c,
            "precision": scores["precision"], "recall": scores["recall"], "f1": scores["f1"], "iou": scores["iou"],
            "damage_err": pot.damage_err.mean(),
            "clean_pct": 100.0 * clean.pred_empty.mean(),
            "fp_road_pct_clean": clean.fp_road_pct.mean(),
        })
    return pd.DataFrame(out).sort_values("f1", ascending=False)


DATASET, INDICES = load_dev_samples()

if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with Pool(6) as pool:
        per_image = pd.DataFrame([r for rows in pool.imap_unordered(evaluate_one_image, INDICES, chunksize=4) for r in rows])
    per_image.to_csv(OUT_DIR / "per_image.csv", index=False)
    summary = summarize(per_image)
    summary.to_csv(OUT_DIR / "summary.csv", index=False)
    print(summary.round(3).to_string(index=False))
