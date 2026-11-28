"""H1.1 — tách cơ chế: làm tối đều (không mép) vs bóng có mép mềm khác nhau, k=0.4."""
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
K = 0.4
METHODS = {f"P_{il}": partial(texture_segment, illum=il, win=31) for il in ["none", "log", "homomorphic"]}


def main() -> None:
    """Chạy điều kiện uniform và 4 mức edge_sigma, in bảng F1/recall."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    conds = {"uniform": None, "edge0": 0.0, "edge4": 4.0, "edge16": 16.0, "edge48": 48.0}
    frames = []
    for name, es in conds.items():
        shaded = []
        for i, s in enumerate(base):
            if es is None:
                hard = s.lane_mask > 0
                soft = hard.astype(np.float32)
            else:
                hard, soft = shadow_over_pothole(s, seed=2000 + i, edge_sigma=es)
            rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
            bgr = cv2.cvtColor(apply_shadow(rgb, soft, K), cv2.COLOR_RGB2BGR)
            shaded.append(dataclasses.replace(s, image_bgr=bgr, shadow_mask=(hard * 255).astype(np.uint8)))
        df = evaluate_methods(shaded, METHODS)
        df["cond"] = name
        frames.append(df)
        print(name, "done", flush=True)
    per = pd.concat(frames, ignore_index=True)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "edge_test_per_image.csv", index=False)
    summ = summarize_by_group(per, group_cols=("method", "cond"))
    summ.to_csv(OUT / "edge_test_summary.csv", index=False)
    for col in ["micro_f1", "micro_recall", "micro_shadow_fp_rate"]:
        print(col)
        print(summ.pivot(index="cond", columns="method", values=col).loc[list(conds)].round(3))


if __name__ == "__main__":
    main()
