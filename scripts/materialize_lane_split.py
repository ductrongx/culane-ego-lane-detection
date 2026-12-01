"""Restore the recorded lane split from a local, extracted CULane copy."""

import argparse
import csv
import json
import shutil
from importlib import import_module
from pathlib import Path


def materialize(split_file, source_root, output):
    prep = import_module("06_prepare_culane")
    with split_file.open(encoding="utf-8-sig", newline="") as file:
        metadata = list(csv.DictReader(file))
    if not metadata:
        raise ValueError("The split file contains no samples.")
    output_rows = []
    for row in metadata:
        source = prep.source_path(row["source_image"])
        if source is None or row["split"] not in {"dev", "eval"}:
            raise ValueError(f"Invalid split row: {row['source_image']}")
        original = source_root.joinpath(*source.parts)
        annotation = original.with_suffix(".lines.txt")
        evidence = prep.geometry(annotation.read_bytes(), (1.5, 3.5))
        if evidence is None:
            raise ValueError(f"Cannot reconstruct ego-lane coordinates: {annotation}")
        truth, sagitta, tier = evidence
        if tier != row["tier"] or abs(sagitta - float(row["sagitta_px"])) > .001:
            raise ValueError(f"Label mismatch for {source}. Use the updated CULane annotations.")
        image = Path(row["split"], "images", *source.parts)
        label = Path(row["split"], "labels", *source.with_suffix(".lines.txt").parts)
        for relative, original_file in ((image, original), (label, annotation)):
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if original_file.resolve() != target.resolve():
                shutil.copyfile(original_file, target)
        output_rows.append(dict(row, image=image.as_posix(), label=label.as_posix(),
                                ego_x_640=json.dumps(truth.round(3).tolist(), separators=(",", ":"))))
    destination = output / "manifest.csv"
    pending = destination.with_suffix(".csv.part")
    with pending.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)
    pending.replace(destination)
    print(f"Restored {len(output_rows)} images in {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, required=True, help="Recorded split metadata CSV")
    parser.add_argument("--source-root", type=Path, required=True, help="Extracted CULane with updated labels")
    parser.add_argument("--output", type=Path, default=Path("data_2"))
    args = parser.parse_args()
    materialize(args.split, args.source_root, args.output)


if __name__ == "__main__":
    main()
