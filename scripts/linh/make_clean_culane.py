"""Filter data_2 into a brighter, reviewed CULane manifest."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "data_2")
    parser.add_argument("--output", type=Path, default=ROOT / "datasets_2.1" / "culane_clean")
    parser.add_argument("--min-brightness", type=float, default=90.0)
    parser.add_argument("--keep-weak", action="store_true")
    args = parser.parse_args()

    with (args.source / "manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    kept = []
    for row in rows:
        if not args.keep_weak and row["visibility_status"] != "auto_pass_needs_review":
            continue
        image = args.source / row["image"]
        gray = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
        if gray is None or float(gray.mean()) <= args.min_brightness:
            continue
        row = dict(row)
        row["image"] = Path(os.path.relpath(args.source / row["image"], args.output)).as_posix()
        if row.get("label"):
            row["label"] = Path(os.path.relpath(args.source / row["label"], args.output)).as_posix()
        kept.append(row)

    if not kept:
        raise SystemExit("No samples pass the clean filter")
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "manifest.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(kept[0]))
        writer.writeheader()
        writer.writerows(kept)
    counts = {split: sum(row["split"] == split for row in kept) for split in ("dev", "eval")}
    print(f"wrote {args.output / 'manifest.csv'}: {len(kept)} rows {counts}")


if __name__ == "__main__":
    main()
