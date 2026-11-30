"""Wavelet energy field and MRF baseline from Wang et al. (2017)."""

import cv2
import numpy as np

from ..core.postprocess import morph_close, morph_open
from ..core.preprocessing import preprocess_gray
from .baselines import Output, SegResult, otsu_threshold


WANG_DEV_PARAMS = {
    "median_ksize": 9,
    "energy_floor": 0.0,
    "candidate_ksize": 9,
    "min_ellipse_area": 600.0,
    "min_ellipticity": 0.17,
    "min_density": 0.08,
    "beta": 0.8,
    "refine_close_ksize": 37,
    "refine_open_ksize": 11,
}
WANG_BOX_PARAMS = {
    **WANG_DEV_PARAMS,
    "min_ellipse_area": 250.0,
    "beta": 0.2,
    "refine_open_ksize": 7,
}


def _wavelet_energy(gray: np.ndarray, road: np.ndarray) -> np.ndarray:
    height, width = gray.shape
    energy = np.zeros(gray.shape, dtype=np.float32)
    approx = gray.astype(np.float32)
    for level in range(1, 4):
        # Replicate the final sample on odd dimensions before 2x2 Haar analysis.
        approx = np.pad(approx, ((0, approx.shape[0] % 2), (0, approx.shape[1] % 2)), mode="edge")
        top_left, top_right = approx[::2, ::2], approx[::2, 1::2]
        bottom_left, bottom_right = approx[1::2, ::2], approx[1::2, 1::2]
        top = top_left + top_right
        bottom = bottom_left + bottom_right
        left = top_left + bottom_left
        right = top_right + bottom_right
        approx = (top + bottom) * 0.5
        if level >= 2:
            diagonal = top_left - top_right - bottom_left + bottom_right
            detail = 0.5 * np.sqrt((top - bottom)**2 + (left - right)**2 + diagonal**2)
            energy += cv2.resize(detail, (width, height), interpolation=cv2.INTER_LINEAR)

    energy /= 2 * np.maximum(gray, 1).astype(np.float32)
    energy[~road] = 0
    peak = energy.max()
    if peak > 0:
        energy /= peak
    return energy


def _largest_component(mask: np.ndarray) -> np.ndarray:
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    if count == 1:
        return mask
    largest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    return labels == largest


def _shape(candidate: np.ndarray) -> dict[str, float]:
    moments = cv2.moments(candidate.astype(np.uint8), binaryImage=True)
    area = moments["m00"]
    if area == 0:
        return {"ellipse_area": 0.0, "ellipticity": 0.0, "density": 0.0}
    covariance = np.array([
        [moments["mu20"], moments["mu11"]],
        [moments["mu11"], moments["mu02"]],
    ]) / area
    minor, major = 4 * np.sqrt(np.maximum(np.linalg.eigvalsh(covariance), 0))
    if minor == 0:
        return {"ellipse_area": 0.0, "ellipticity": 0.0, "density": 0.0}
    ellipse_area = np.pi * major * minor / 4
    # Equation (11) as printed, including the direction of both ratios.
    return {
        "ellipse_area": float(ellipse_area),
        "ellipticity": float(major / minor),
        "density": float(major**2 / (4 * np.pi * ellipse_area)),
    }


def _detect_candidate(
    energy: np.ndarray, road: np.ndarray, energy_floor: float, ksize: int
) -> tuple[int, np.ndarray, np.ndarray]:
    trimmed = np.where(energy >= energy_floor, energy, 0)
    energy_u8 = np.rint(trimmed * 255).astype(np.uint8)
    threshold, _ = otsu_threshold(energy_u8[road])
    binary = road & (energy_u8 > threshold)
    opened = morph_open(binary, ksize)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    expanded = cv2.dilate(opened.astype(np.uint8), kernel).astype(bool) & road
    return threshold, binary, _largest_component(expanded)


def _close_refinement(mask: np.ndarray, valid: np.ndarray, ksize: int) -> np.ndarray:
    closed = _largest_component(morph_close(mask, 7) & valid)
    return morph_close(closed, ksize) & valid


def _clean_refinement(closed: np.ndarray, valid: np.ndarray, ksize: int) -> np.ndarray:
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    eroded = cv2.erode(closed.astype(np.uint8), disk, borderType=cv2.BORDER_CONSTANT, borderValue=0)
    core = _largest_component(eroded > 0)
    restored = cv2.dilate(core.astype(np.uint8), disk)
    # The mask represents the region enclosed by the outer boundary, including holes.
    contours, _ = cv2.findContours(restored, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(restored, contours, -1, 1, cv2.FILLED)
    return restored.astype(bool) & valid


def _mrf(
    rgb: np.ndarray, energy: np.ndarray, road: np.ndarray, beta: float, iterations: int
) -> tuple[np.ndarray, np.ndarray]:
    values = energy[road]
    labels = np.zeros(road.shape, dtype=bool)
    if values.size < 2 or values.min() == values.max():
        return labels, labels.copy()

    # Two-cluster k-means with deterministic initial labels and one attempt.
    initial_labels = (values > (values.min() + values.max()) / 2).astype(np.int32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 20, 1e-5)
    _, clusters, centers = cv2.kmeans(
        values[:, None], 2, initial_labels[:, None], criteria, 1, cv2.KMEANS_USE_INITIAL_LABELS
    )
    foreground = clusters[:, 0] == centers[:, 0].argmax()
    labels[road] = foreground
    initial = labels.copy()

    samples = rgb[road].astype(np.float64)
    costs = []
    for members in (~foreground, foreground):
        group = samples[members]
        centered = group - group.mean(axis=0)
        covariance = centered.T @ centered / len(group) + 4.0 * np.eye(3)
        residual = samples - group.mean(axis=0)
        transformed = residual @ np.linalg.inv(covariance)
        costs.append(0.5 * (np.sum(transformed * residual, axis=1) + np.linalg.slogdet(covariance)[1]))

    unary_delta = np.zeros(road.shape, dtype=np.float32)
    unary_delta[road] = costs[1] - costs[0]
    neighbors = np.ones((3, 3), dtype=np.uint8)
    neighbors[1, 1] = 0
    degree = cv2.filter2D(road.astype(np.uint8), -1, neighbors, borderType=cv2.BORDER_CONSTANT)
    # Inside each parity group, no two pixels are 8-neighbors. Updating one
    # group at a time gives ICM updates with the latest neighboring labels.
    groups = [(slice(y, None, 2), slice(x, None, 2)) for y in range(2) for x in range(2)]
    for _ in range(iterations):
        before = labels.copy()
        for group in groups:
            foreground_count = cv2.filter2D(
                labels.astype(np.uint8), -1, neighbors, borderType=cv2.BORDER_CONSTANT
            )
            delta = unary_delta[group] + beta * (degree[group] - 2.0 * foreground_count[group])
            labels[group] = road[group] & ((delta < 0) | ((delta == 0) & labels[group]))
        if np.array_equal(before, labels):
            break
    return initial, labels


def wang_wavelet(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    *,
    energy_floor: float = 0.3,
    min_ellipse_area: float = 15000,
    min_ellipticity: float = 0.17,
    min_density: float = 0.12,
    beta: float = 0.8,
    mrf_iterations: int = 12,
    median_ksize: int = 3,
    candidate_ksize: int = 5,
    refine_close_ksize: int = 37,
    refine_open_ksize: int = 21,
    blur_ksize: int = 1,
    return_steps: bool = False,
) -> Output:
    """Segment one pothole candidate (RGB uint8 and lane mask in, bool mask out).

    With return_steps=True, include the energy, candidate and refinement masks.
    Shape thresholds are applied to the largest component before MRF refinement.
    """
    if image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb must have dtype uint8")
    if not 0 <= energy_floor <= 1:
        raise ValueError("energy_floor must be between 0 and 1")
    for ksize in (median_ksize, candidate_ksize, refine_close_ksize, refine_open_ksize):
        if ksize < 1 or ksize % 2 == 0:
            raise ValueError("Morphology kernel sizes must be positive odd integers")
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize=blur_ksize)
    filtered = cv2.medianBlur(blurred, median_ksize)
    energy = _wavelet_energy(filtered, road)
    threshold, binary, candidate = _detect_candidate(energy, road, energy_floor, candidate_ksize)
    info = _shape(candidate)
    accepted = (
        info["ellipse_area"] > min_ellipse_area
        and info["ellipticity"] > min_ellipticity
        and info["density"] > min_density
    )
    initial = np.zeros_like(road)
    refined = np.zeros_like(road)
    final = np.zeros_like(road)
    if accepted:
        initial, refined = _mrf(image_rgb, energy, road, beta, mrf_iterations)
        closed = _close_refinement(refined, road, refine_close_ksize)
        final = _clean_refinement(closed, road, refine_open_ksize)

    if not return_steps:
        return final
    info.update(otsu_threshold=float(threshold) / 255, candidate_accepted=float(accepted))
    steps = {
        "gray": gray,
        "wavelet_energy": energy,
        "threshold_mask": binary,
        "candidate": candidate,
        "mrf_initial": initial,
        "mrf_mask": refined,
        "final_mask": final,
        "outer_edge": cv2.Canny(final.astype(np.uint8) * 255, 50, 150) > 0,
    }
    return SegResult(final, steps, info)
