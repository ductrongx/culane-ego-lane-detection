"""H-M2 — chọn ngưỡng σ_W cố định cho từng biến thể bước ② trên TUNE, chấm dưới 4 điều kiện bóng."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "otsu_forced_split" / "code"))
sys.path.insert(0, str(HERE.parents[2] / "median_retinex" / "code"))
from run_otsu import load_sets  # noqa: E402
from run_median import make_shadow  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import preprocess_gray
from pothole_shadow.core import apply_shadow
from pothole_shadow.core.postprocess import postprocess
from pothole_shadow.proposed import local_std, remove_illumination

OUT = HERE.parents[1] / "results"
VARIANTS = {
    "log": {"illum": "log"},
    "hp2": {"illum": "homomorphic", "sigma": 2, "gamma_l": 0.0, "gamma_h": 1.0},
    "med15": {"illum": "median", "median_k": 15},
    "med31": {"illum": "median", "median_k": 31},
    "med61": {"illum": "median", "median_k": 61},
}
GRID = np.round(np.arange(0.02, 0.1601, 0.01), 3)


def sigma_w(rgb: np.ndarray, lane: np.ndarray, kw: dict):
    """Bước ②+③ của P (y hệt texture_segment): trả (σ_W, road)."""
    _, blurred, road = preprocess_gray(rgb, lane, 3)
    return local_std(remove_illumination(blurred, **kw), road, 31), road


def counts(sw, road, gt, thr: float, shadow=None) -> dict:
    """Ngưỡng cố định → hậu xử lý chung → đếm TP/FP/FN (và FP trong bóng)."""
    pred = postprocess((sw > thr) & road, road)
    g = gt & road
    out = {"tp": int((pred & g).sum()), "fp": int((pred & ~g & road).sum()), "fn": int((~pred & g).sum())}
    if shadow is not None:
        out["fp_sh"], out["sh_px"] = int((pred & ~g & shadow).sum()), int((shadow & road).sum())
    return out


def f1(tp, fp, fn) -> float:
    """F1 = 2TP / (2TP + FP + FN)."""
    return 2 * tp / max(2 * tp + fp + fn, 1)


def tune() -> dict:
    """Quét GRID trên TUNE (không bóng), trả {biến thể: ngưỡng có micro-F1 cao nhất}."""
    tune_set, _ = load_sets()
    acc = {(v, t): np.zeros(3) for v in VARIANTS for t in GRID}
    for s in tune_set:
        rgb, gt = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), s.pothole_mask > 0
        for v, kw in VARIANTS.items():
            sw, road = sigma_w(rgb, s.lane_mask, kw)
            for t in GRID:
                c = counts(sw, road, gt, t)
                acc[(v, t)] += [c["tp"], c["fp"], c["fn"]]
    rows = [{"variant": v, "thr": t, "f1": f1(*a)} for (v, t), a in acc.items()]
    pd.DataFrame(rows).to_csv(OUT / "tune_grid.csv", index=False)
    best = pd.DataFrame(rows).sort_values("f1", ascending=False).groupby("variant").head(1).set_index("variant")
    print("ngưỡng chọn trên TUNE:\n", best.round(3))
    return best["thr"].to_dict()


def test(thr: dict) -> pd.DataFrame:
    """Chấm mỗi biến thể với ngưỡng đã chọn dưới 4 điều kiện bóng; trả bảng micro."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    rows = []
    for cond in ["noshadow", "edge4", "edge0", "dapple"]:
        acc = {v: np.zeros(5) for v in VARIANTS}
        for i, s in enumerate(base):
            k, hard, soft = make_shadow(s, i, cond)
            rgb = apply_shadow(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), soft, k)
            for v, kw in VARIANTS.items():
                sw, road = sigma_w(rgb, s.lane_mask, kw)
                c = counts(sw, road, s.pothole_mask > 0, thr[v], shadow=hard if k < 1 else np.zeros_like(hard))
                acc[v] += [c["tp"], c["fp"], c["fn"], c["fp_sh"], c["sh_px"]]
        for v, (tp, fp, fn, fsh, shp) in acc.items():
            rows.append({"variant": v, "cond": cond, "thr": thr[v], "precision": tp / max(tp + fp, 1),
                         "recall": tp / max(tp + fn, 1), "f1": f1(tp, fp, fn),
                         "shadow_fp_rate": fsh / shp if shp else np.nan})
        print(cond, "done", flush=True)
    return pd.DataFrame(rows)


def main() -> None:
    """TUNE → TEST, lưu CSV, in bảng pivot."""
    OUT.mkdir(parents=True, exist_ok=True)
    res = test(tune())
    res.to_csv(OUT / "test_summary.csv", index=False)
    order = ["noshadow", "edge4", "edge0", "dapple"]
    for col in ["f1", "precision", "recall", "shadow_fp_rate"]:
        print(col); print(res.pivot(index="variant", columns="cond", values=col)[order].loc[list(VARIANTS)].round(3))


if __name__ == "__main__":
    main()
