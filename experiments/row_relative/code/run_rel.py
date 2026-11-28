"""H-R1 — chọn rel_thr trên TUNE, so Otsu / fixed 0.09 / relative trên TEST."""
import sys
from functools import partial
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "otsu_forced_split" / "code"))
from run_otsu import COLS, P, load_sets, pick  # noqa: E402

from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group

OUT = Path(__file__).resolve().parents[1] / "results"


def main() -> None:
    """TUNE → chọn rel_thr → TEST, in 3 bảng và lưu CSV."""
    tune, test = load_sets()
    rel = {f"rel_{t}": partial(P, rel_thr=t) for t in [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]}
    best = pick(tune, rel)
    print("chọn:", best)
    methods = {"otsu": P, "fixed_0.09": partial(P, fixed_thr=0.09), best: rel[best]}
    per = evaluate_methods(test, methods)
    per["has_pothole"] = per["gt_area"] > 0
    per["fp_road_pct"] = 100 * per["fp"] / per["road_area"]
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "rel_test_per_image.csv", index=False)
    print("\nTEST — trộn")
    print(summarize_by_group(per, group_cols=("method",))[COLS].round(3).to_string(index=False))
    print("\nTEST — chỉ ảnh có ổ gà")
    print(summarize_by_group(per[per.has_pothole], group_cols=("method",))[COLS].round(3).to_string(index=False))
    nop = per[~per.has_pothole]
    print("\nẢnh KHÔNG ổ gà: % ảnh sạch, median % mặt đường bị tô nhầm")
    print(nop.groupby("method").agg(clean=("fp", lambda x: (x == 0).mean()), fp_pct_median=("fp_road_pct", "median")).round(3))


if __name__ == "__main__":
    main()
