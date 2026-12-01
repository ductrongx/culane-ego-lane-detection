"""Discover local adapters without importing unused algorithms."""

from collections.abc import Callable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Comparison:
    """Two annotated BGR uint8 images for the same source frame."""

    baseline: np.ndarray
    proposed: np.ndarray


@dataclass(frozen=True)
class Detector:
    baseline_label: str
    proposed_label: str
    compare: Callable[[np.ndarray], Comparison]
    compare_video: Callable[[np.ndarray], Comparison] | None = None
    video_proposed_label: str | None = None
    video_fps_limit: float | None = None


def compare_frame(compare: Callable[[np.ndarray], Comparison], frame: np.ndarray) -> Comparison:
    result = compare(frame)
    if not isinstance(result, Comparison):
        raise TypeError("compare(frame) phải trả về một Comparison.")
    for output in (result.baseline, result.proposed):
        if (not isinstance(output, np.ndarray) or output.dtype != np.uint8
                or output.ndim != 3 or output.shape[2] != 3 or not output.size):
            raise ValueError("Ảnh kết quả của package phải là mảng BGR uint8 có 3 kênh.")
    return result


def discover(source_root: Path) -> dict[str, str]:
    plugins = {"lane_curvature": "lane_curvature.demo_plugin"}
    if source_root.is_dir():
        plugins.update((path.parent.name, f"{path.parent.name}.demo_plugin")
                       for path in sorted(source_root.glob("*/demo_plugin.py"))
                       if path.parent.name.isidentifier())
    return plugins


def load(module_name: str) -> Detector:
    module = import_module(module_name)
    detector = module.create_detector()
    if not isinstance(detector, Detector) or not callable(detector.compare):
        raise TypeError("create_detector() phải trả về một Detector.")
    limit = detector.video_fps_limit
    if limit is not None and (not np.isfinite(limit) or limit <= 0):
        raise ValueError("Giới hạn FPS của package phải là số dương hữu hạn.")
    return detector
