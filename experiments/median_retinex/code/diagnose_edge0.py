"""H-M1 chẩn đoán (EXPLORATORY): ngưỡng Otsu hiệu dụng (đơn vị σ_W) và % FP sát viền bóng theo điều kiện."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_median import make_shadow  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import otsu_threshold
from pothole_shadow.core import apply_shadow
from pothole_shadow.proposed import local_std, median_retinex, texture_segment


def effective_threshold(rgb, lane, k_med: int) -> float:
    """Lặp lại bước ③ của P để lấy ngưỡng Otsu quy về đơn vị σ_W: t_eff = t/255 · p99.5(σ_W)."""
    road = lane > 0
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (3, 3), 0)
    sw = local_std(median_retinex(g, k_med), road, 31)
    hi = float(np.percentile(sw[road], 99.5))
    t, _ = otsu_threshold(np.clip(sw / hi * 255, 0, 255).astype(np.uint8)[road])
    return t / 255 * hi


def main() -> None:
    """In trung vị ngưỡng hiệu dụng và % FP trong dải ±15 px quanh viền bóng."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    rows = []
    for cond in ["noshadow", "edge4", "edge0"]:
        for i, s in enumerate(base):
            k, hard, soft = make_shadow(s, i, cond)
            rgb = apply_shadow(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), soft, k)
            band = cv2.morphologyEx(hard.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((31, 31), np.uint8)) > 0
            for km in [15, 31]:
                pred = texture_segment(rgb, s.lane_mask, illum="median", median_k=km, win=31)
                fp = pred & (s.pothole_mask == 0) & (s.lane_mask > 0)
                rows.append({"cond": cond, "k_med": km, "t_eff": effective_threshold(rgb, s.lane_mask, km),
                             "fp": int(fp.sum()), "fp_band": int((fp & band).sum()), "band_px": int((band & (s.lane_mask > 0)).sum()),
                             "road_px": int((s.lane_mask > 0).sum())})
    d = pd.DataFrame(rows)
    out = d.groupby(["k_med", "cond"]).agg(t_eff_median=("t_eff", "median"), fp=("fp", "sum"), fp_band=("fp_band", "sum"),
                                            band_px=("band_px", "sum"), road_px=("road_px", "sum"))
    out["fp_in_band_%"] = 100 * out.fp_band / out.fp
    out["band_area_%"] = 100 * out.band_px / out.road_px
    print(out[["t_eff_median", "fp", "fp_in_band_%", "band_area_%"]].round(3))


if __name__ == "__main__":
    main()
