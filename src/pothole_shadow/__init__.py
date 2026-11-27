import sys

# Package initialization for pothole_shadow
from .dataset import RoadSample, RoadDataset
from .core import postprocess, as_bool
from .evaluation import estimate_shadow_mask, stratify_shadow_sample, evaluate, aggregate
from .core import postprocess as _postprocess_module
from .evaluation import metrics as _metrics_module

# Cho phép import kiểu cũ (ví dụ: from pothole_shadow.metrics import ...) mà không cần file proxy
sys.modules.setdefault("pothole_shadow.metrics", _metrics_module)
sys.modules.setdefault("pothole_shadow.postprocess", _postprocess_module)

__all__ = [
    "estimate_shadow_mask",
    "stratify_shadow_sample",
    "RoadSample",
    "RoadDataset",
    "postprocess",
    "as_bool",
    "evaluate",
    "aggregate",
]
