"""H-M1 — P với khử chiếu sáng median vs log / high-pass Gauss, 4 điều kiện bóng."""
import dataclasses
import sys
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "p_ablation" / "code"))
from run_e4_synthetic import shadow_over_pothole  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.core import apply_shadow, synthetic_shadow
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
METHODS = {
    "P_log": partial(texture_segment, illum="log", win=31),
    "P_hp2": partial(texture_segment, illum="homomorphic", sigma=2, gamma_l=0.0, gamma_h=1.0, win=31),
    **{f"P_med{k}": partial(texture_segment, illum="median", median_k=k, win=31) for k in [15, 31, 61]},
}


def make_shadow(s, i: int, cond: str):
    """Trả (k, hard, soft) cho một điều kiện bóng."""
    if cond == "dapple":
        hard, soft = synthetic_shadow(s.lane_mask, seed=3000 + i, cover=0.4, blob_sigma=8.0, edge_sigma=1.0)
        return 0.4, hard, soft
    k, es = {"noshadow": (1.0, 4.0), "edge4": (0.4, 4.0), "edge0": (0.4, 0.0)}[cond]
    hard, soft = shadow_over_pothole(s, seed=2000 + i, edge_sigma=es)
    return k, hard, soft


def main() -> None:
    """Chạy 4 điều kiện × 5 phương pháp, lưu CSV, in bảng."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    conds = ["noshadow", "edge4", "edge0", "dapple"]
    frames = []
    for cond in conds:
        shaded = []
        for i, s in enumerate(base):
            k, hard, soft = make_shadow(s, i, cond)
            rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
            bgr = cv2.cvtColor(apply_shadow(rgb, soft, k), cv2.COLOR_RGB2BGR)
            shaded.append(dataclasses.replace(s, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8)))
        df = evaluate_methods(shaded, METHODS)
        df["cond"] = cond
        frames.append(df)
        print(cond, "done", flush=True)
    per = pd.concat(frames, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "median_per_image.csv", index=False)
    summ = summarize_by_group(per, group_cols=("method", "cond"))
    summ.to_csv(OUT / "median_summary.csv", index=False)
    for col in ["micro_f1", "micro_precision", "micro_recall", "micro_shadow_fp_rate"]:
        print(col)
        print(summ.pivot(index="method", columns="cond", values=col)[conds].loc[list(METHODS)].round(3))


if __name__ == "__main__":
    main()
