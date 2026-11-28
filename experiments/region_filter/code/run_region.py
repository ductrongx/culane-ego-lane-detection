"""H-V1 — ứng viên ngưỡng thấp → đặc trưng vùng → dò quy tắc AND trên TUNE → chấm trên TEST."""
import itertools
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
for sub in ["otsu_forced_split", "median_retinex", "illum_fixed_thr"]:
    sys.path.insert(0, str(HERE.parents[2] / sub / "code"))
from run_otsu import load_sets  # noqa: E402
from run_median import make_shadow  # noqa: E402
from run_fixed import sigma_w  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.baselines import preprocess_gray
from pothole_shadow.core import apply_shadow
from pothole_shadow.core.postprocess import postprocess
from pothole_shadow.proposed import log_intensity, row_relative
from pothole_shadow.proposed.region_filter import region_features

OUT = HERE.parents[1] / "results"
KW = {"illum": "median", "median_k": 15}
GRID = {"a": [0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.5], "s": [0, .4, .5, .6, .7],
        "e": [np.inf, 2, 3, 4, 6], "d": [np.inf, 0, -.05, -.1]}


def regions_of(samples, shadows=None) -> tuple:
    """Trả (bảng vùng, bảng ảnh): mỗi vùng có đặc trưng + tp/size; mỗi ảnh có gt_px, has_pothole."""
    regs, imgs = [], []
    for i, s in enumerate(samples):
        rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
        if shadows is not None:
            k, _, soft = shadows(s, i)
            rgb = apply_shadow(rgb, soft, k)
        sw, road = sigma_w(rgb, s.lane_mask, KW)
        cand = postprocess((row_relative(sw, road) > 1.5) & (sw > 0.04) & road, road)
        _, blurred, _ = preprocess_gray(rgb, s.lane_mask, 3)
        labels, df = region_features(cand, sw, log_intensity(blurred), road)
        gt = (s.pothole_mask > 0) & road
        if len(df):
            df["size"] = [int((labels == r).sum()) for r in df.region]
            df["tp"] = [int(((labels == r) & gt).sum()) for r in df.region]
            df["img"] = i
            regs.append(df)
        imgs.append({"img": i, "sample_id": s.sample_id, "gt_px": int(gt.sum()), "has_pothole": bool(gt.any())})
    return (pd.concat(regs, ignore_index=True) if regs else pd.DataFrame()), pd.DataFrame(imgs)


def keep(reg: pd.DataFrame, a, s, e, d) -> np.ndarray:
    """Vùng thoả quy tắc AND."""
    return ((reg.rough_contrast >= a) & (reg.solidity >= s) & (reg.elongation <= e) & (reg.darkness <= d)).to_numpy()


def score(reg, img, rule) -> dict:
    """Micro P/R/F1 pixel + % ảnh không ổ gà sạch, sau khi chỉ giữ các vùng thoả rule."""
    k = keep(reg, *rule) if len(reg) else np.zeros(0, bool)
    tp = reg.tp[k].sum() if len(reg) else 0
    fp = (reg["size"] - reg.tp)[k].sum() if len(reg) else 0
    fn = img.gt_px.sum() - tp
    nop = img[~img.has_pothole].img
    dirty = set(reg.img[k]) if len(reg) else set()
    return {"precision": tp / max(tp + fp, 1), "recall": tp / max(tp + fn, 1), "f1": 2 * tp / max(2 * tp + fp + fn, 1),
            "clean_pct": 100 * np.mean([j not in dirty for j in nop]) if len(nop) else np.nan}


def main() -> None:
    """Dò quy tắc trên TUNE, in phân bố đặc trưng, chấm A/B/C."""
    OUT.mkdir(parents=True, exist_ok=True)
    tune_set, test_set = load_sets()
    reg, img = regions_of(tune_set)
    reg["is_pothole"] = reg.tp / reg["size"] >= 0.5
    print("Trung vị đặc trưng vùng trên TUNE (ổ gà vs không):")
    print(reg.groupby("is_pothole")[["rough_contrast", "darkness", "solidity", "elongation", "area_pct"]].median().round(3))
    print("số vùng:", reg.is_pothole.value_counts().to_dict())

    rules = list(itertools.product(*GRID.values()))
    g = pd.DataFrame([{"rule": r, **score(reg, img, r)} for r in rules])
    g.to_csv(OUT / "tune_rules.csv", index=False)
    no_filter = (0, 0, np.inf, np.inf)
    main_rule = g.sort_values("f1").iloc[-1]["rule"]
    clean_rule = g[g.clean_pct >= 30].sort_values("f1").iloc[-1]["rule"]
    chosen = {"no_filter": no_filter, "main": main_rule, "clean30": clean_rule}
    print("\nQuy tắc (a=rough_contrast≥, s=solidity≥, e=elongation≤, d=darkness≤):")
    for n, r in chosen.items():
        print(f"  {n:9s} {r}  TUNE:", {k: round(v, 3) for k, v in score(reg, img, r).items()})

    ds = RoadDataset(split="dev", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
    pot = [ds[i] for i in range(0, len(ds), 4)]
    ex = [s for s in RoadDataset(split="extra", only_potholes=True, metadata_path=ROOT / "data/metadata_full.csv")
          if s.shadow_mask is not None and s.shadow_tier != "tier_1"]
    tests = {"A_dev_mixed": regions_of(test_set),
             "B_dev_edge4": regions_of(pot, shadows=lambda s, i: make_shadow(s, i, "edge4")),
             "C_extra_tier2+3": regions_of(ex)}
    rows = []
    for t, (r, im) in tests.items():
        for n, rule in chosen.items():
            rows.append({"test": t, "rule": n, **score(r, im, rule)})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "test_summary.csv", index=False)
    print(); print(res.round(3).to_string(index=False))

    r, im = tests["C_extra_tier2+3"]
    print("\nF1 từng ảnh extra (tier_2+3):")
    for n, rule in chosen.items():
        f = []
        for _, row in im.iterrows():
            sub = r[r.img == row.img] if len(r) else r
            f.append(round(score(sub, im[im.img == row.img], rule)["f1"], 2))
        print(f"  {n:9s}", dict(zip([x[4:] for x in im.sample_id], f)))


if __name__ == "__main__":
    main()
