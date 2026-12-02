"""Load prepared lane datasets in the detector's fixed image coordinates."""

import csv
from dataclasses import dataclass
import json
from pathlib import Path

import cv2
import numpy as np

from .features import ROWS, SIZE, resize_image


TIERS = ("near_straight", "mild_curve", "clear_curve")
SCREENED = "auto_pass_needs_review"
DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
DEFAULT_MANIFEST = DATA_ROOT / "manifest.csv"


@dataclass(frozen=True)
class Sample:
    source: str
    image: Path
    split: str
    tier: str
    clip: str
    sagitta: float
    visibility: str
    min_paint: float
    truth: np.ndarray
    source_category: str = ""
    row_transform: tuple[float, float] | None = None

    def read_image(self) -> np.ndarray:
        image = cv2.imdecode(np.fromfile(self.image, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Cannot decode {self.image}")
        image = resize_image(image)
        if self.row_transform is not None:
            scale, offset = self.row_transform
            matrix = np.array([[1., 0., 0.], [0., scale, offset]])
            image = cv2.warpAffine(image, matrix, SIZE, borderMode=cv2.BORDER_REPLICATE)
        return image


def _comma_rows(manifest: Path):
    metadata = json.loads(manifest.with_name("summary.json").read_text(encoding="utf-8"))
    native = np.asarray(metadata["rows_640"], dtype=float)
    if (metadata["size_wh"] != list(SIZE) or native.ndim != 1 or len(native) < 2
            or not np.isfinite(native).all() or np.any(np.diff(native) <= 0)
            or native[0] < 0 or native[-1] >= SIZE[1]):
        raise ValueError(f"Invalid normalized lane geometry in {manifest.with_name('summary.json')}")
    # Map the dataset-wide ROI to the detector grid. Preserve x coordinates so
    # the lateral error tolerance stays in the original 640 px coordinate system.
    scale = (ROWS[-1] - ROWS[0]) / (native[-1] - native[0])
    offset = ROWS[0] - scale * native[0]
    row_queries = np.linspace(native[0], native[-1], len(ROWS))
    return native, row_queries, (float(scale), float(offset))


def _comma_truth(label: Path, native, row_queries):
    pairs = np.loadtxt(label, ndmin=2)
    if pairs.shape != (2, len(native) * 2) or not np.all(pairs[:, 1::2] == native):
        raise ValueError(f"Lane label rows do not match the documented image ROI: {label}")
    return np.stack([np.interp(row_queries, native, side) for side in pairs[:, ::2]])


def load_samples(manifest: Path, split: str, *, limit: int | None = None) -> list[Sample]:
    samples = []
    splits = {"dev": set(), "eval": set()}
    sources = set()
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        comma = "recording_session" in (reader.fieldnames or ())
        if comma:
            native, row_queries, transform = _comma_rows(manifest)
        else:
            transform = None
        for row in reader:
            source, role = row["source_image"], row["split"]
            clip = row["recording_session" if comma else "clip"]
            if source in sources or role not in splits:
                raise ValueError(f"Invalid or duplicate manifest row for {source}")
            sources.add(source)
            splits[role].add(clip)
            if role != split:
                continue
            truth = (_comma_truth(manifest.parent / row["label"], native, row_queries) if comma
                     else np.array(json.loads(row["ego_x_640"]), dtype=float))
            if (truth.shape != (2, len(ROWS)) or not np.isfinite(truth).all()
                    or np.any(truth[1] <= truth[0]) or np.any((truth < 0) | (truth >= SIZE[0]))
                    or row["tier"] not in TIERS):
                raise ValueError(f"Invalid lane annotations or tier for {source}")
            samples.append(Sample(source, manifest.parent / row["image"], role,
                                  row["tier"], clip, float(row["sagitta_px"]),
                                  row["visibility_status"], min(float(row["left_paint"]), float(row["right_paint"])),
                                  truth, row.get("source_category", ""), transform))
    if splits["dev"] & splits["eval"]:
        raise ValueError("DEV and EVAL share a source recording group")
    if not samples:
        raise ValueError(f"No {split.upper()} samples in {manifest}")
    if limit is None:
        return samples
    # Small runs still exercise all strata and preserve split membership.
    buckets = [[sample for sample in samples if sample.tier == tier] for tier in TIERS]
    interleaved = [bucket[i] for i in range(max(map(len, buckets))) for bucket in buckets if i < len(bucket)]
    return interleaved[:limit]
