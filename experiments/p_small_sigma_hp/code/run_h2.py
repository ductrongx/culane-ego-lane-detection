"""H2 — quét σ high-pass (γL=0) dưới 3 điều kiện bóng; ghi bảng F1/recall/shadow FP."""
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
from pothole_shadow.core import apply_shadow
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
METHODS = {"P_log": partial(texture_segment, illum="log", win=31)}
for s in [2, 4, 8, 16]:
    METHODS[f"P_hp{s}"] = partial(texture_segment, illum="homomorphic", sigma=s, gamma_l=0.0, gamma_h=1.0, win=31)
CONDS = {"noshadow": (1.0, 4.0), "edge4": (0.4, 4.0), "edge0": (0.4, 0.0)}


def main() -> None:
    """Chạy mọi (điều kiện × phương pháp), lưu CSV, in bảng pivot."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    frames = []
    for name, (k, es) in CONDS.items():
        shaded = []
        for i, s in enumerate(base):
            hard, soft = shadow_over_pothole(s, seed=2000 + i, edge_sigma=es)
            rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
            bgr = cv2.cvtColor(apply_shadow(rgb, soft, k), cv2.COLOR_RGB2BGR)
            shaded.append(dataclasses.replace(s, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8)))
        df = evaluate_methods(shaded, METHODS)
        df["cond"] = name
        frames.append(df)
        print(name, "done", flush=True)
    per = pd.concat(frames, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "h2_per_image.csv", index=False)
    summ = summarize_by_group(per, group_cols=("method", "cond"))
    summ.to_csv(OUT / "h2_summary.csv", index=False)
    for col in ["micro_f1", "micro_precision", "micro_recall", "micro_shadow_fp_rate"]:
        print(col)
        print(summ.pivot(index="method", columns="cond", values=col)[list(CONDS)].round(3))


if __name__ == "__main__":
    main()
