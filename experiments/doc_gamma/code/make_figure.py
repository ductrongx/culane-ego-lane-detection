"""Vẽ hình so sánh H-G1: ảnh có bóng viền mềm (edge4) + dự đoán của 3 biến thể, mỗi ảnh một hàng."""
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import run_gamma  # noqa: E402,F401  (ghi đè VARIANTS của run_fixed)
from run_fixed import VARIANTS, sigma_w, make_shadow  # noqa: E402

from pothole_shadow import RoadDataset
from pothole_shadow.core import apply_shadow
from pothole_shadow.core.postprocess import postprocess

THR = {"hp3.3_doc": 0.11, "hp3.3_gl0": 0.07, "med15": 0.08}  # chọn trên TUNE (results/tune_grid.csv)


def overlay(rgb, pred, gt, shadow):
    """Tô màu: xanh lá = đúng ổ gà, đỏ = tô nhầm, viền vàng = mép bóng, viền trắng = nhãn ổ gà."""
    out = rgb.copy()
    out[pred & gt] = (0.4 * out[pred & gt] + 0.6 * np.array([40, 200, 90])).astype(np.uint8)
    out[pred & ~gt] = (0.4 * out[pred & ~gt] + 0.6 * np.array([230, 50, 50])).astype(np.uint8)
    for m, c in [(shadow, (255, 210, 0)), (gt, (255, 255, 255))]:
        cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cs, -1, c, 2)
    return out


def main(ids):
    """Vẽ các hàng [ảnh có bóng | doc | γL=0 | med15] cho các chỉ số ảnh `ids`."""
    ds = RoadDataset(split="dev", only_potholes=True, metadata_path="data/metadata_full.csv")
    base = [ds[i] for i in range(0, len(ds), 4)]
    rows = []
    for i in ids:
        s = base[i]
        k, hard, soft = make_shadow(s, i, "edge4")
        rgb = apply_shadow(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), soft, k)
        gt, sh = s.pothole_mask > 0, hard > 0
        tiles = [overlay(rgb, np.zeros_like(gt), gt, sh)]
        for v in VARIANTS:
            sw, road = sigma_w(rgb, s.lane_mask, VARIANTS[v])
            tiles.append(overlay(rgb, postprocess((sw > THR[v]) & road, road), gt, sh))
        row = np.hstack([cv2.resize(t, (360, int(360 * t.shape[0] / t.shape[1]))) for t in tiles])
        rows.append(row)
    out = HERE.parents[1] / "results" / "hg1_examples.jpg"
    cv2.imwrite(str(out), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])
    print(out)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [3, 17, 40])
