"""Build a clean two-boundary manifest from the downloaded TuSimple subset."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "hao_lane_detection" / "tusimple"
OUTPUT = ROOT / "datasets_2.1" / "tusimple_clean"
ROWS = np.arange(215, 321, 5)
T = np.linspace(-1, 1, len(ROWS))
NATIVE = np.array([1280.0, 720.0])
SIZE = np.array([640.0, 360.0])


def tier_of(sagitta: float) -> str:
    if sagitta < 1.5:
        return "near_straight"
    if sagitta < 3.5:
        return "mild_curve"
    return "clear_curve"


def main() -> None:
    records = [json.loads(line) for line in (SOURCE / "subset_label.json").read_text().splitlines() if line.strip()]
    rows = []
    for record in records:
        image_path = SOURCE / record["raw_file"]
        image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
        if image is None:
            continue
        if float(image.mean()) <= 60.0:
            continue
        h = np.asarray(record["h_samples"], dtype=np.float64)
        target_y = ROWS * (NATIVE[1] / SIZE[1])
        lanes = []
        for lane in record["lanes"]:
            values = np.asarray(lane, dtype=np.float64)
            valid = values >= 0
            if valid.sum() < 2:
                continue
            if target_y.min() < h[valid].min() or target_y.max() > h[valid].max():
                continue
            x = np.interp(target_y, h[valid], values[valid]) * (SIZE[0] / NATIVE[0])
            if np.all((x >= 0) & (x < SIZE[0])):
                lanes.append(x)
        left = [lane for lane in lanes if lane[-1] < SIZE[0] / 2]
        right = [lane for lane in lanes if lane[-1] > SIZE[0] / 2]
        if not left or not right:
            continue
        truth = np.array([max(left, key=lambda lane: lane[-1]), min(right, key=lambda lane: lane[-1])])
        width = truth[1] - truth[0]
        if np.min(width) < 20 or not 65 <= width[-1] <= 520:
            continue
        sagitta = abs(float(np.polyfit(T, truth.mean(axis=0), 2)[0]))
        rows.append({
            "split": "eval",
            "tier": tier_of(sagitta),
            "image": Path(os.path.relpath(SOURCE / record["raw_file"], OUTPUT)).as_posix(),
            "label": "",
            "source_image": record["raw_file"],
            "clip": str(Path(record["raw_file"]).parent),
            "source_category": "tusimple",
            "sagitta_px": f"{sagitta:.5f}",
            "left_paint": "1.0",
            "right_paint": "1.0",
            "visibility_status": "auto_pass_needs_review",
            "ego_x_640": json.dumps(truth.round(3).tolist(), separators=(",", ":")),
        })
    if not rows:
        raise SystemExit("No clean TuSimple frames")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "manifest.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    counts = {tier: sum(row["tier"] == tier for row in rows) for tier in ("near_straight", "mild_curve", "clear_curve")}
    print(f"wrote {OUTPUT / 'manifest.csv'}: {len(rows)} frames {counts}")


if __name__ == "__main__":
    main()
