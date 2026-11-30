from .postprocess import (
    as_bool,
    morph_open,
    morph_close,
    remove_small_components,
    postprocess,
)
from .shadow_synth import apply_shadow, synthetic_shadow
from .preprocessing import preprocess_gray, processing_regions

__all__ = [
    "as_bool",
    "morph_open",
    "morph_close",
    "remove_small_components",
    "postprocess",
    "preprocess_gray",
    "processing_regions",
    "synthetic_shadow",
    "apply_shadow",
]
