"""Horizontal localization metrics in the common 640 px coordinate system."""

import numpy as np


def lane_metrics(truth: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    if prediction.shape != truth.shape:
        raise ValueError("Prediction and truth must describe the same lanes and rows")
    delta = np.abs(prediction - truth)
    finite = np.isfinite(delta)
    capped = np.where(finite, np.minimum(delta, 50), 50)
    within = finite & (delta <= 5)
    return {
        "acc5": float(within.mean()),
        "left_acc5": float(within[0].mean()),
        "right_acc5": float(within[1].mean()),
        "mae_cap50": float(capped.mean()),
        "missing": float(1 - finite.mean()),
        "far_endpoint_cap50": float(capped[:, 0].max()),
        "near_endpoint_cap50": float(capped[:, -1].max()),
        "endpoint_cap50": float(capped[:, [0, -1]].max()),
    }
