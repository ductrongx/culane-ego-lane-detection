"""Export bounding boxes from the project's existing binary POTHOLE masks."""

import argparse
import csv
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOURCES = {"raw": DATA / "raw" / "Dataset", "additional": DATA / "additional_shadow_samples"}
DEFAULT_PADDING = 0.20


def boxes_from_mask(mask: np.ndarray, padding: float = DEFAULT_PADDING) -> list[list[int]]:
    """Return one [x, y, width, height] box per 8-connected region."""
    height, width = mask.shape
    _, _, stats, _ = cv2.connectedComponentsWithStats(
        (mask > 0).astype(np.uint8), connectivity=8
    )
    boxes = []
    for x, y, w, h, _ in stats[1:].tolist():
        pad_x = round(min(width, w * padding))
        pad_y = round(min(height, h * padding))
        left = max(0, x - pad_x)
        top = max(0, y - pad_y)
        right = min(width, x + w + pad_x)
        bottom = min(height, y + h + pad_y)
        boxes.append([left, top, right - left, bottom - top])
    return sorted(boxes, key=lambda box: (box[1], box[0]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "eval", "extra"), help="Limit the export to one split.")
    parser.add_argument(
        "--padding", type=float, default=DEFAULT_PADDING,
        help="Extra margin per side as a fraction of box size (default: %(default)s).",
    )
    parser.add_argument("--preview-count", type=int, default=0, help="Draw boxes on this many original images.")
    parser.add_argument("--output-dir", type=Path, default=DATA, help="Directory for boxes.json (default: data).")
    args = parser.parse_args()
    if not math.isfinite(args.padding) or args.padding < 0:
        parser.error("--padding must be finite and nonnegative")
    if args.preview_count < 0:
        parser.error("--preview-count must be nonnegative")

    # Metadata supplies split names, while files on disk determine which masks are exported.
    split_by_mask = {}
    metadata = DATA / "metadata.csv"
    if metadata.is_file():
        with metadata.open(encoding="utf-8-sig", newline="") as stream:
            split_by_mask = {
                Path(row["pothole_rel_path"]).as_posix(): row["split"]
                for row in csv.DictReader(stream) if row["pothole_rel_path"]
            }
    elif args.split in {"dev", "eval"}:
        parser.error("--split dev or eval requires data/metadata.csv")

    samples = []
    cv2.setNumThreads(1)
    for source, folder in SOURCES.items():
        if not folder.is_dir():
            raise FileNotFoundError(f"Cannot find dataset directory: {folder}")
        for mask_path in sorted(folder.rglob("*_POTHOLE.png")):
            mask_rel = mask_path.relative_to(ROOT).as_posix()
            split = split_by_mask.get(mask_rel, "extra" if source == "additional" else None)
            if args.split is not None and args.split != split:
                continue
            mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
            if mask is None:
                raise FileNotFoundError(f"Cannot read POTHOLE mask: {mask_path}")
            if not mask.any():
                continue
            sample_id = mask_path.stem.removesuffix("_POTHOLE")
            image_path = mask_path.with_name(f"{sample_id}_RAW.jpg")
            image = cv2.imread(str(image_path))
            if image is None:
                raise FileNotFoundError(f"Cannot read original image: {image_path}")
            if image.shape[:2] != mask.shape:
                raise ValueError(f"POTHOLE mask dimensions differ from the original image: {mask_path}")
            samples.append({
                "sample_id": sample_id,
                "source": source,
                "split": split,
                "image": image_path.relative_to(ROOT).as_posix(),
                "pothole_mask": mask_rel,
                "boxes_xywh": boxes_from_mask(mask, args.padding),
            })

    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "boxes.json"
    samples_by_id = {sample["sample_id"]: sample for sample in samples}
    if path.is_file():
        previous = json.loads(path.read_text(encoding="utf-8-sig"))
        for sample in previous["samples"]:
            if sample.get("box_source", previous.get("box_source")) != "manual":
                continue
            if args.split is None or sample.get("split") == args.split:
                samples_by_id[sample["sample_id"]] = {**sample, "box_source": "manual"}
    samples = list(samples_by_id.values())

    previews = args.output_dir / "previews"
    if args.preview_count and samples:
        previews.mkdir(exist_ok=True)
    for sample in samples[:args.preview_count]:
        image_path = ROOT / sample["image"]
        image = cv2.imread(str(image_path))
        if image is None:
            raise FileNotFoundError(f"Cannot read preview image: {image_path}")
        for x, y, w, h in sample["boxes_xywh"]:
            cv2.rectangle(image, (x, y), (x + w - 1, y + h - 1), (0, 220, 255), 2)
        path = previews / f"{sample['sample_id']}.jpg"
        if not cv2.imwrite(str(path), image):
            raise OSError(f"Cannot write preview: {path}")

    manifest = {"box_source": "ground_truth_pothole_mask", "padding_per_side": args.padding, "samples": samples}
    stream = NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False, mode="w", encoding="utf-8")
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Exported {sum(len(s['boxes_xywh']) for s in samples)} boxes from {len(samples)} images to {path}")


if __name__ == "__main__":
    main()
