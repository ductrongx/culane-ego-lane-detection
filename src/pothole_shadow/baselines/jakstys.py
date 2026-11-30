"""Radial pothole contour detection from Jakštys et al. (2016), §3.2."""

import cv2
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial.distance import cdist
from skimage.draw import line

from ..core.preprocessing import preprocess_gray
from .baselines import Output, SegResult


def _radial_candidates(dark: np.ndarray, center: tuple[int, int]) -> list[np.ndarray]:
    """Build angularly ordered groups of (x, y, run length) candidates."""
    height, width = dark.shape
    perimeter = (
        [(x, 0) for x in range(width)]
        + [(width - 1, y) for y in range(1, height)]
        + [(x, height - 1) for x in range(width - 2, -1, -1)]
        + [(0, y) for y in range(height - 2, 0, -1)]
    )
    rays = []
    occurrences: dict[tuple[int, int], list[tuple[int, int]]] = {}
    cx, cy = center
    for index, (x, y) in enumerate(perimeter):
        yy, xx = line(cy, cx, y, x)
        transitions = np.diff(dark[yy, xx].astype(np.int8), prepend=0, append=0)
        starts = np.flatnonzero(transitions == 1)
        ends = np.flatnonzero(transitions == -1)
        ray = []
        for start, end in zip(starts, ends, strict=True):
            point = (int(xx[end - 1]), int(yy[end - 1]))
            if point == center:
                continue
            occurrences.setdefault(point, []).append((index, len(ray)))
            ray.append((*point, int(end - start)))
        rays.append(ray)

    # One representative per repeated endpoint. Split the angular order at
    # the largest gap so duplicates spanning the first ray keep a middle ray.
    groups: list[list[tuple[int, int, int]]] = [[] for _ in rays]
    for hits in occurrences.values():
        indices = [index for index, _ in hits]
        gaps = np.diff(indices, append=indices[0] + len(rays))
        middle = (int(gaps.argmax()) + 1 + len(hits) // 2) % len(hits)
        ray_index, point_index = hits[middle]
        groups[ray_index].append(rays[ray_index][point_index])
    return [np.asarray(group, dtype=np.int32) for group in groups if group]


def _closed_path(groups: list[np.ndarray], center: tuple[int, int]) -> np.ndarray:
    """Find the cheapest complete turn through consecutive candidate groups."""
    first = min(range(len(groups)), key=lambda i: len(groups[i]))
    groups = groups[first:] + groups[:first] + [groups[first]]
    offsets = np.cumsum([0, *(len(group) for group in groups)])
    sources, targets, costs = [], [], []
    for i, (left, right) in enumerate(zip(groups, groups[1:])):
        node_cost = [
            0.6 * group[:, 2] + 0.15 * np.linalg.norm(group[:, :2] - center, axis=1)
            for group in (left, right)
        ]
        cost = node_cost[0][:, None] + node_cost[1] + 0.25 * cdist(left[:, :2], right[:, :2])
        sources.append(np.repeat(np.arange(offsets[i], offsets[i + 1]), len(right)))
        targets.append(np.tile(np.arange(offsets[i + 1], offsets[i + 2]), len(left)))
        costs.append(cost.ravel())
    size = int(offsets[-1])
    graph = csr_matrix(
        (np.concatenate(costs), (np.concatenate(sources), np.concatenate(targets))),
        shape=(size, size),
    )
    starts = np.arange(len(groups[0]))
    ends = offsets[-2] + starts
    distance, predecessor = dijkstra(graph, indices=starts, return_predecessors=True)
    best = int(np.argmin(distance[starts, ends]))
    vertex = int(ends[best])
    path = []
    while vertex != best:
        vertex = int(predecessor[best, vertex])
        path.append(vertex)
    return np.concatenate(groups)[path[::-1], :2]


def _filter_path(path: np.ndarray) -> np.ndarray:
    """Walk the nearest of up to ten forward neighbours, as in §3.2."""
    kept = [0]
    while kept[-1] < len(path) - 1:
        i = kept[-1]
        forward = path[i + 1:i + 11]
        distances = ((forward - path[i]) ** 2).sum(axis=1)
        kept.append(i + 1 + int(distances.argmin()))
    return path[kept]


def jakstys_radial(
    image_rgb: np.ndarray,
    lane_mask: np.ndarray,
    *,
    blur_ksize: int = 1,
    block_size: int = 31,
    offset: float = 3.0,
    max_width: int = 700,
    return_steps: bool = False,
) -> Output:
    """Extract one contour from a crop expected to contain a centred pothole."""
    if image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb must have dtype uint8")
    if block_size < 3 or block_size % 2 == 0 or max_width < 3:
        raise ValueError("block_size must be odd and both sizes must be at least 3")
    if not np.isfinite(offset):
        raise ValueError("offset must be finite")
    gray, blurred, road = preprocess_gray(image_rgb, lane_mask, blur_ksize)
    height, width = gray.shape
    if width > max_width:
        size = (max_width, max(1, round(height * max_width / width)))
        blurred = cv2.resize(blurred, size, interpolation=cv2.INTER_NEAREST)
        valid = cv2.resize(road.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST).astype(bool)
    else:
        valid = road
    h, w = valid.shape
    center = (w // 2, h // 2)
    cx, cy = center
    dark = np.zeros_like(valid)
    filled = np.zeros(valid.shape, dtype=np.uint8)
    candidates = np.zeros_like(valid)
    boundary = np.zeros_like(filled)
    groups = []
    if min(h, w) >= 3 and valid[cy, cx]:
        dark = (cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, offset,
        ) > 0) & valid
        groups = _radial_candidates(dark, center)
        if len(groups) >= 3:
            path = _closed_path(groups, center)
            contour = _filter_path(path)
            if len(contour) < 3 or cv2.pointPolygonTest(contour, center, False) <= 0:
                contour = path
            if cv2.pointPolygonTest(contour, center, False) > 0:
                cv2.fillPoly(filled, [contour], 1)
                cv2.polylines(boundary, [contour], True, 1)

    def original_size(mask: np.ndarray) -> np.ndarray:
        return cv2.resize(mask.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)

    final = original_size(filled) & road
    if not return_steps:
        return final
    for group in groups:
        candidates[group[:, 1], group[:, 0]] = True
    center_mask = np.zeros_like(valid)
    center_mask[cy, cx] = True
    return SegResult(
        final,
        {
            "gray": gray,
            "center": original_size(center_mask),
            "threshold_mask": original_size(dark),
            "candidate_points": original_size(candidates),
            "outer_edge": original_size(boundary) & road,
            "final_mask": final,
        },
        {"rays_with_candidates": float(len(groups)), "center_in_lane": float(valid[cy, cx])},
    )
