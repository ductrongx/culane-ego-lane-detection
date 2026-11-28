"""H-O1 — chọn fixed_thr / min_eta trên TUNE, chấm Otsu vs 2 thay thế trên TEST (dev, không bóng)."""
from functools import partial
from pathlib import Path

import pandas as pd

from pothole_shadow import RoadDataset
from pothole_shadow.evaluation.runner import evaluate_methods, summarize_by_group
from pothole_shadow.proposed import texture_segment

OUT = Path(__file__).resolve().parents[1] / "results"
P = partial(texture_segment, illum="log", win=31)
COLS = ["method", "n_images", "micro_precision", "micro_recall", "micro_f1", "micro_iou"]


def load_sets():
    """Trả (tune, test): mỗi tập = ảnh có ổ gà + ảnh không ổ gà của dev, tách theo chỉ số."""
    pot = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    alld = RoadDataset(split="dev", metadata_path="data/metadata_full.csv")
    nopot = [j for j in range(len(alld)) if not bool(alld.df.iloc[j]["has_pothole"])]
    tune = [pot[i] for i in range(2, len(pot), 4)] + [alld[j] for j in nopot[2::8]]
    test = [pot[i] for i in range(0, len(pot), 4)] + [alld[j] for j in nopot[0::8]]
    return tune, test


def pick(tune, grid: dict) -> str:
    """Chạy lưới trên TUNE, in bảng, trả tên cấu hình có micro-F1 cao nhất."""
    s = summarize_by_group(evaluate_methods(tune, grid), group_cols=("method",))
    print(s[COLS].round(3).to_string(index=False))
    return s.sort_values("micro_f1", ascending=False).iloc[0]["method"]


def main() -> None:
    """TUNE → chọn tham số → TEST, lưu CSV."""
    tune, test = load_sets()
    print(f"TUNE {len(tune)} ảnh, TEST {len(test)} ảnh")
    fixed = {f"fixed_{t}": partial(P, fixed_thr=t) for t in [.05, .06, .07, .08, .09, .10, .12]}
    eta = {f"eta_{e}": partial(P, min_eta=e) for e in [.3, .4, .5, .6, .7]}
    best_f, best_e = pick(tune, fixed), pick(tune, eta)
    print("chọn:", best_f, best_e)

    methods = {"otsu": P, best_f: fixed[best_f], best_e: eta[best_e]}
    per = evaluate_methods(test, methods)
    per["has_pothole"] = per["gt_area"] > 0
    OUT.mkdir(parents=True, exist_ok=True)
    per.to_csv(OUT / "otsu_test_per_image.csv", index=False)
    print("\nTEST — trộn (có + không ổ gà)")
    print(summarize_by_group(per, group_cols=("method",))[COLS].round(3).to_string(index=False))
    print("\nTEST — chỉ ảnh có ổ gà")
    print(summarize_by_group(per[per.has_pothole], group_cols=("method",))[COLS].round(3).to_string(index=False))
    nop = per[~per.has_pothole]
    print("\nẢnh KHÔNG ổ gà: % ảnh bị tô ít nhất 1 vùng")
    print(nop.assign(any_fp=nop["fp"] > 0).groupby("method")["any_fp"].mean().round(3).to_string())


if __name__ == "__main__":
    main()
