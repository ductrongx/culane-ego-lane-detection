"""H-L1 — so sánh B2 / P_log có và không loại vạch Hough, 99 ảnh dev không bóng."""
from functools import partial
from pathlib import Path

import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import BASELINES
from pothole_shadow.core.lane_lines import with_line_suppression
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
P_LOG = partial(texture_segment, illum="log", win=31)
METHODS = {
    "B2": BASELINES["B2_adaptive_local"],
    "B2+Hough": with_line_suppression(BASELINES["B2_adaptive_local"]),
    "P_log": P_LOG,
    "P_log+Hough": with_line_suppression(P_LOG),
}


def main() -> None:
    """Chạy 4 phương pháp, lưu CSV, in bảng."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    per = evaluate_methods([ds[i] for i in range(0, len(ds), 4)], METHODS)
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "hough_per_image.csv", index=False)
    summ = summarize_by_group(per, group_cols=("method",))
    summ.to_csv(OUT / "hough_summary.csv", index=False)
    cols = ["method", "micro_precision", "micro_recall", "micro_f1", "micro_iou", "macro_damage_abs_err"]
    print(summ[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
