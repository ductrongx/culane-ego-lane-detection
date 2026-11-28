"""E-EVAL — chạy 3 cấu hình đã khoá trên eval (+ extra), lưu số liệu từng ảnh và ảnh ghép để so sánh.

Chạy:  .venv/bin/python experiments/eval_compare/code/run_eval.py --sample   (thử nhanh 4 ảnh/tier → results/sample/)
       .venv/bin/python experiments/eval_compare/code/run_eval.py            (toàn bộ eval + extra → results/full/)
"""
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "to_human"))
from make_gallery import make_overlay  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.proposed import texture_segment

META = ROOT / "data/metadata_full.csv"
METHODS = {
    "doc": {"illum": "homomorphic", "sigma": 3.3, "gamma_l": 0.5, "gamma_h": 1.5},
    "med15_fixed": {"illum": "median", "median_k": 15, "fixed_thr": 0.08},
    "med15_dual": {"illum": "median", "median_k": 15, "rel_thr": 2.0, "fixed_thr": 0.05},
}
TILE_W = 320


def tile(img: np.ndarray) -> np.ndarray:
    """Thu nhỏ một ô về bề rộng TILE_W."""
    return cv2.resize(img, (TILE_W, int(img.shape[0] * TILE_W / img.shape[1])), interpolation=cv2.INTER_AREA)


def process(s, split: str, img_dir) -> list:
    """Chạy 3 cấu hình trên một ảnh; trả các dòng TP/FP/FN. Nếu img_dir khác None thì ghi ảnh ghép
    [ảnh gốc + nhãn | doc | med15_fixed | med15_dual] vào đó."""
    rgb = cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB)
    lane = s.lane_mask > 0
    gt = (s.pothole_mask > 0) & lane
    sh = (s.shadow_mask > 0) if s.shadow_mask is not None else None
    base = {"sample_id": s.sample_id, "split": split, "has_pothole": bool(gt.any()), "tier": s.shadow_tier or "tier_1",
            "shadow_pct": round(100 * float((sh & lane).sum()) / max(int(lane.sum()), 1), 1) if sh is not None else None,
            "lane_px": int(lane.sum()), "gt_px": int(gt.sum())}
    tiles, rows = [], []
    if img_dir is not None:
        orig = make_overlay(rgb, np.zeros_like(lane), np.zeros_like(lane), lane, sh)
        cs, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(orig, cs, -1, (30, 90, 255), 3)   # nhãn ổ gà = viền xanh dương
        tiles.append(tile(orig))
    for m, kw in METHODS.items():
        p = texture_segment(rgb, s.lane_mask, win=31, **kw) & lane
        rows.append({**base, "method": m, "tp": int((p & gt).sum()), "fp": int((p & ~gt).sum()), "fn": int((~p & gt).sum())})
        if img_dir is not None:
            tiles.append(tile(make_overlay(rgb, p, gt, lane, sh)))
    if img_dir is not None:
        cv2.imwrite(str(img_dir / f"{s.sample_id}.jpg"), cv2.cvtColor(np.hstack(tiles), cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 75])
    return rows


def run_tier_sample(out: Path, per_tier: int = 4) -> pd.DataFrame:
    """Thử nhanh: mỗi tier bóng lấy `per_tier` ảnh eval có ổ gà (ngẫu nhiên, seed 0)."""
    rows = []
    for tier in ["tier_1", "tier_2", "tier_3"]:
        ds = RoadDataset(split="eval", shadow_tier=tier, only_potholes=True, metadata_path=META)
        for j in sorted(random.Random(0).sample(range(len(ds)), min(per_tier, len(ds)))):
            rows += process(ds[j], "eval", out / "gallery")
    return pd.DataFrame(rows)


def run_full(out: Path) -> pd.DataFrame:
    """Toàn bộ eval + extra; chỉ vẽ ảnh có ổ gà + 30 ảnh eval không ổ gà (seed 0)."""
    meta = pd.read_csv(META)
    nopot = sorted(meta[(meta.split == "eval") & ~meta.has_pothole].sample_id)
    want = set(meta[meta.has_pothole & meta.split.isin(["eval", "extra"])].sample_id) | set(random.Random(0).sample(nopot, 30))
    rows = []
    for split in ["eval", "extra"]:
        ds = RoadDataset(split=split, metadata_path=META)
        for j in range(len(ds)):
            s = ds[j]
            rows += process(s, split, out / "gallery" if s.sample_id in want else None)
            if j % 100 == 0:
                print(split, j, len(ds), flush=True)
    return pd.DataFrame(rows)


def micro(d: pd.DataFrame) -> dict:
    """Micro P/R/F1 + % ảnh có ổ gà bắt được ≥1 px ổ gà + % ảnh không ổ gà sạch."""
    tp, fp, fn = d.tp.sum(), d.fp.sum(), d.fn.sum()
    pot, nopot = d[d.has_pothole], d[~d.has_pothole]
    return {"n": len(d), "precision": round(tp / max(tp + fp, 1), 3), "recall": round(tp / max(tp + fn, 1), 3),
            "f1": round(2 * tp / max(2 * tp + fp + fn, 1), 3),
            "hit_pct": round(100 * (pot.tp > 0).mean(), 1) if len(pot) else None,
            "clean_pct": round(100 * (nopot.fp == 0).mean(), 1) if len(nopot) else None}


if __name__ == "__main__":
    sample = "--sample" in sys.argv
    out = HERE.parents[1] / "results" / ("sample" if sample else "full")
    (out / "gallery").mkdir(parents=True, exist_ok=True)
    df = run_tier_sample(out) if sample else run_full(out)
    df.to_csv(out / "per_image.csv", index=False)
    summ = {f"{t}|{m}": micro(d) for (t, m), d in df.groupby(["tier", "method"])}
    json.dump(summ, open(out / "summary.json", "w"), ensure_ascii=False, indent=1)
    print(pd.DataFrame(summ).T.to_string())
