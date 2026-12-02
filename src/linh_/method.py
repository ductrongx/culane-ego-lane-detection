"""Adaptive curvature selector: P on clearly curved frames, hyperbola otherwise.

The selector is image-only: the curvature cue is the quadratic bend of the B1
fit on the ridge points, so no annotation is used at prediction time.  The
``SelectorConfig`` exposes every threshold so experiments can sweep and lock
them on DEV without touching the production defaults.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from lane_curvature.baselines import b1
from lane_curvature.features import ROWS, T
from lane_curvature.proposed import (CENTER_MEAN, CENTER_SCALE, PConfig, WIDTH_MEAN, WIDTH_SCALE,
                                    proposed)
from ha.proposed import HyperbolaConfig, hyperbola_ransac

# Locked by E2 on DEV (600 frames); see experiments/linh/outputs/e2/selected_params.json.
CURVE_THRESHOLD = 6.0
FAR_DISAGREEMENT = 80.0
TAIL_ALPHA = 0.95
TAIL_ANCHOR = 270.0
GEOMETRY_MARGIN = 0.0
P_BEND_LIMIT = 8
HYPERBOLA_INLIER = 4.0

P_CONFIG = PConfig(bend_limit=P_BEND_LIMIT)
HYPERBOLA_CONFIG = HyperbolaConfig(inlier_px=HYPERBOLA_INLIER)


@dataclass(frozen=True)
class SelectorConfig:
    curve_threshold: float = CURVE_THRESHOLD
    far_disagreement: float = FAR_DISAGREEMENT
    tail_alpha: float = TAIL_ALPHA
    tail_anchor: float = TAIL_ANCHOR
    geometry_margin: float = GEOMETRY_MARGIN
    use_tail: bool = True
    use_far: bool = True
    use_geometry: bool = True
    force: str | None = None  # "p" | "hyperbola" for the E3 ablation

    def __post_init__(self) -> None:
        if self.force not in (None, "p", "hyperbola"):
            raise ValueError("force must be None, 'p' or 'hyperbola'")
        if self.curve_threshold < 0 or self.geometry_margin < 0 or not 0 <= self.tail_alpha <= 1:
            raise ValueError("Invalid selector thresholds")


DEFAULT_CONFIG = SelectorConfig()


def tail_shrink(curves: np.ndarray, config: SelectorConfig = DEFAULT_CONFIG) -> np.ndarray:
    """Shrink extrapolation below the hood anchor; rows > 270 have no lane evidence."""
    if not config.use_tail:
        return curves.copy()
    out = curves.copy()
    hood = ROWS > config.tail_anchor
    if not hood.any():
        return out
    anchor = np.array([np.interp(config.tail_anchor, ROWS, side) for side in curves])[:, None]
    out[:, hood] = anchor + config.tail_alpha * (curves[:, hood] - anchor)
    return out


def _geometry_cost(curves: np.ndarray) -> float:
    if not np.isfinite(curves).all():
        return float("inf")
    width = curves[1] - curves[0]
    center = (curves[1] + curves[0]) / 2
    anchors = np.array([0, len(ROWS) // 2, len(ROWS) - 1])
    return float(np.mean(((width[anchors] - WIDTH_MEAN) / WIDTH_SCALE) ** 2
                         + ((center[anchors] - CENTER_MEAN) / CENTER_SCALE) ** 2))


def _sagitta(curves: np.ndarray) -> float:
    finite = np.isfinite(curves).all(axis=0)
    if finite.sum() < 3:
        return 0.0
    return abs(float(np.polyfit(T[finite], curves[:, finite].mean(axis=0), 2)[0]))


def select(observations, image, *, p=None, ha=None, b1_curve=None,
           config: SelectorConfig = DEFAULT_CONFIG):
    """Return (chosen, p, ha, sagitta). Reuse precomputed candidates when supplied."""
    p = proposed(observations, P_CONFIG).x if p is None else p
    ha = hyperbola_ransac(image, cfg=HYPERBOLA_CONFIG) if ha is None else ha
    b1_curve = b1(observations) if b1_curve is None else b1_curve
    sagitta = _sagitta(b1_curve)
    p_tail = tail_shrink(p, config)
    if config.force == "hyperbola":
        return ha, p, ha, sagitta
    if config.force == "p":
        return p_tail, p, ha, sagitta
    far = float(np.nanmax(np.abs(p_tail[:, :4] - ha[:, :4])))
    curved = sagitta > config.curve_threshold or (config.use_far and far > config.far_disagreement)
    chosen = p_tail if curved else ha
    # A curvature model that violates the ego-lane prior loses to the fallback.
    if config.use_geometry and _geometry_cost(ha) + config.geometry_margin < _geometry_cost(p_tail):
        chosen = ha
    if np.isfinite(chosen).sum() < 4:
        chosen = ha if chosen is p_tail else p_tail
    return chosen, p, ha, sagitta
