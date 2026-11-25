"""Test cho src/pothole_shadow/dataset.py (đồng bộ kích thước shadow_mask)."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pothole_shadow import RoadDataset, evaluate  # noqa: E402


def test_shadow_mask_resized_to_lane_mask(tmp_path: Path):
    """shadow_mask lưu ở (640, 1024) phải được resize về (630, 1024) theo lane_mask và nhị phân 0/255."""
    (tmp_path / "raw").mkdir()
    (tmp_path / "masks").mkdir()
    (tmp_path / "shadows").mkdir()

    h_orig, w_orig = 630, 1024
    h_canvas, w_canvas = 640, 1024

    img = np.full((h_orig, w_orig, 3), 120, dtype=np.uint8)
    lane = np.zeros((h_orig, w_orig), dtype=np.uint8)
    lane[200:600, 100:900] = 255
    pothole = np.zeros((h_orig, w_orig), dtype=np.uint8)
    pothole[300:340, 400:460] = 255

    shadow = np.zeros((h_canvas, w_canvas), dtype=np.uint8)
    shadow[250:500, 200:700] = 255

    cv2.imwrite(str(tmp_path / "raw" / "s1.jpg"), img)
    cv2.imwrite(str(tmp_path / "masks" / "s1_LANE.png"), lane)
    cv2.imwrite(str(tmp_path / "masks" / "s1_POTHOLE.png"), pothole)
    cv2.imwrite(str(tmp_path / "shadows" / "s1_SHADOW.png"), shadow)

    meta = pd.DataFrame(
        [
            {
                "sample_id": "s1",
                "state": "DF",
                "route": "251",
                "split": "eval",
                "has_pothole": True,
                "has_crack": False,
                "shadow_tier": "tier_3",
                "shadow_ratio_percent": 35.0,
                "shadow_overlaps_pothole": True,
                "raw_rel_path": "raw/s1.jpg",
                "lane_rel_path": "masks/s1_LANE.png",
                "pothole_rel_path": "masks/s1_POTHOLE.png",
                "shadow_rel_path": "shadows/s1_SHADOW.png",
            }
        ]
    )
    meta_path = tmp_path / "metadata.csv"
    meta.to_csv(meta_path, index=False)

    ds = RoadDataset(split="eval", only_potholes=True, metadata_path=meta_path, root_dir=tmp_path)
    sample = ds[0]

    assert sample.shadow_mask is not None
    assert sample.shadow_mask.shape == (h_orig, w_orig)
    assert set(np.unique(sample.shadow_mask)).issubset({0, 255})

    # Phải chạy mượt qua evaluate() không bị ValueError lệch kích thước
    metrics = evaluate(
        sample.pothole_mask,
        sample.pothole_mask,
        lane_mask=sample.lane_mask,
        shadow_mask=sample.shadow_mask,
    )
    assert metrics["iou"] == 1.0
    assert metrics["shadow_fp_rate"] == 0.0
