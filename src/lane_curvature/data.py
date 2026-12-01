"""Load the prepared CULane manifest without deriving model inputs from labels."""

import csv
from dataclasses import dataclass
import json
from pathlib import Path

import cv2
import numpy as np

from .features import ROWS, SIZE, resize_image


TIERS = ("near_straight", "mild_curve", "clear_curve")
SCREENED = "auto_pass_needs_review"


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

    def read_image(self) -> np.ndarray:
        image = cv2.imdecode(np.fromfile(self.image, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Cannot decode {self.image}")
        return resize_image(image)


def load_samples(manifest: Path, split: str, *, limit: int | None = None) -> list[Sample]:
    samples = []
    splits = {"dev": set(), "eval": set()}
    sources = set()
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            source, role, clip = row["source_image"], row["split"], row["clip"]
            if source in sources or role not in splits:
                raise ValueError(f"Invalid or duplicate manifest row for {source}")
            sources.add(source)
            splits[role].add(clip)
            if role != split:
                continue
            truth = np.array(json.loads(row["ego_x_640"]), dtype=float)
            if (truth.shape != (2, len(ROWS)) or not np.isfinite(truth).all()
                    or np.any(truth[1] <= truth[0]) or np.any((truth < 0) | (truth >= SIZE[0]))
                    or row["tier"] not in TIERS):
                raise ValueError(f"Invalid lane annotations or tier for {source}")
            samples.append(Sample(source, manifest.parent / row["image"], role,
                                  row["tier"], clip, float(row["sagitta_px"]),
                                  row["visibility_status"], min(float(row["left_paint"]), float(row["right_paint"])),
                                  truth, row.get("source_category", "")))
    if splits["dev"] & splits["eval"]:
        raise ValueError("CULane DEV and EVAL share a video clip")
    if not samples:
        raise ValueError(f"No {split.upper()} samples in {manifest}")
    if limit is None:
        return samples
    # Small runs still exercise all strata and preserve split membership.
    buckets = [[sample for sample in samples if sample.tier == tier] for tier in TIERS]
    interleaved = [bucket[i] for i in range(max(map(len, buckets))) for bucket in buckets if i < len(bucket)]
    return interleaved[:limit]
