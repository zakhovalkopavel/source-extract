"""
source_extract.diagrams.tracing.critical_point_finder — Inflections and corners on a traced stroke.
"""
from __future__ import annotations

import math

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT


def count_turns(pixels: list[tuple[float, float]]) -> int:
    """How many heading turns stay above ``turnDeg`` after nearby turns merge."""
    if len(pixels) < 3:
        return 0
    pts = _smooth(np.asarray(pixels, float), int(CURVE_FIT["smoothRadius"]))
    limit = math.radians(float(CURVE_FIT["turnDeg"]))
    found = [i for i in range(1, len(pts) - 1) if _turn(pts, i) >= limit]
    if not found:
        return 0
    merged = 1
    previous = found[0]
    for index in found[1:]:
        if float(np.linalg.norm(pts[index] - pts[previous])) >= float(CURVE_FIT["mergePx"]):
            merged += 1
            previous = index
    return merged


def find_critical_points(pixels: list[tuple[float, float]]) -> list[int]:
    """Indices of ends, corners and inflections along ``pixels``.

    The stroke is smoothed before headings and curvature are read, so a
    one-pixel jog is not a corner. Nearby detections collapse to one index.
    """
    if len(pixels) < 2:
        return list(range(len(pixels)))
    pts = np.asarray(pixels, float)
    smooth = _smooth(pts, int(CURVE_FIT["smoothRadius"]))
    found = {0, len(pts) - 1}
    if len(pts) >= int(CURVE_FIT["minStroke"]):
        found.update(_corners(smooth))
        found.update(_inflections(smooth))
        found.update(_turns(smooth))
    return _long_spans(_merged(sorted(found), pts, float(CURVE_FIT["mergePx"])), pts, float(CURVE_FIT["minSpanPx"]))


def _smooth(pts: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0 or len(pts) < 3:
        return pts.copy()
    kernel = np.ones(2 * radius + 1) / (2 * radius + 1)
    padded = np.pad(pts, ((radius, radius), (0, 0)), mode="edge")
    xs = np.convolve(padded[:, 0], kernel, mode="valid")
    ys = np.convolve(padded[:, 1], kernel, mode="valid")
    return np.column_stack([xs, ys])


def _corners(pts: np.ndarray) -> list[int]:
    span = int(CURVE_FIT["headingSpan"])
    limit = math.radians(float(CURVE_FIT["cornerDeg"]))
    found: list[int] = []
    for i in range(span, len(pts) - span):
        before = pts[i] - pts[i - span]
        after = pts[i + span] - pts[i]
        if np.linalg.norm(before) < 1.0 or np.linalg.norm(after) < 1.0:
            continue
        a0 = math.atan2(before[1], before[0])
        a1 = math.atan2(after[1], after[0])
        turn = abs((a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi)
        if turn >= limit:
            found.append(i)
    return found


def _inflections(pts: np.ndarray) -> list[int]:
    span = int(CURVE_FIT["headingSpan"])
    floor = float(CURVE_FIT["curvatureFloor"])
    kappa = np.zeros(len(pts))
    for i in range(span, len(pts) - span):
        kappa[i] = _curvature(pts[i - span], pts[i], pts[i + span])
    found: list[int] = []
    i = span + 1
    while i < len(pts) - span:
        if kappa[i - 1] * kappa[i] >= 0.0 or abs(kappa[i - 1]) < 1e-9:
            i += 1
            continue
        left = i - 1
        while left > span and abs(kappa[left]) < floor:
            left -= 1
        right = i
        while right < len(pts) - span - 1 and abs(kappa[right]) < floor:
            right += 1
        if kappa[left] * kappa[right] < 0.0 and abs(kappa[left]) >= floor and abs(kappa[right]) >= floor:
            found.append((left + right) // 2)
        i = right + 1
    return found


def _turns(pts: np.ndarray) -> list[int]:
    """Local extrema of x or y: the stroke turns back, so one coordinate is multi-valued."""
    reach = 3.0
    window = 16
    found: list[int] = []
    for axis in (0,):
        for i in range(2, len(pts) - 2):
            before = pts[i, axis] - pts[i - 2, axis]
            after = pts[i + 2, axis] - pts[i, axis]
            if before * after >= 0.0:
                continue
            left = pts[max(0, i - window):i, axis]
            right = pts[i + 1:min(len(pts), i + window + 1), axis]
            if len(left) == 0 or len(right) == 0:
                continue
            if abs(pts[i, axis] - left[0]) < reach or abs(right[-1] - pts[i, axis]) < reach:
                continue
            found.append(i)
    return found


def _curvature(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    v1 = b - a
    v2 = c - b
    cross = float(v1[0] * v2[1] - v1[1] * v2[0])
    scale = float(np.linalg.norm(v1) * np.linalg.norm(v2) * np.linalg.norm(c - a))
    if scale < 1e-9:
        return 0.0
    return cross / scale


def _merged(indices: list[int], pts: np.ndarray, merge_px: float) -> list[int]:
    """Keep one index per cluster, the sharpest interior turn."""
    interior = indices[1:-1]
    clusters: list[list[int]] = []
    for index in interior:
        if clusters and float(np.linalg.norm(pts[index] - pts[clusters[-1][-1]])) < merge_px:
            clusters[-1].append(index)
        else:
            clusters.append([index])
    kept = [indices[0]]
    for cluster in clusters:
        kept.append(max(cluster, key=lambda i: _turn(pts, i)))
    if float(np.linalg.norm(pts[indices[-1]] - pts[kept[-1]])) < merge_px and len(kept) > 1:
        kept[-1] = indices[-1]
    elif kept[-1] != indices[-1]:
        kept.append(indices[-1])
    return kept


def _long_spans(indices: list[int], pts: np.ndarray, min_span: float) -> list[int]:
    """Drop an interior anchor that would leave a span shorter than ``min_span``."""
    kept = [indices[0]]
    for index in indices[1:-1]:
        if float(np.linalg.norm(pts[index] - pts[kept[-1]])) < min_span:
            continue
        if float(np.linalg.norm(pts[indices[-1]] - pts[index])) < min_span:
            continue
        kept.append(index)
    kept.append(indices[-1])
    return kept


def _turn(pts: np.ndarray, index: int) -> float:
    span = min(int(CURVE_FIT["headingSpan"]), index, len(pts) - 1 - index)
    if span < 1:
        return 0.0
    before = pts[index] - pts[index - span]
    after = pts[index + span] - pts[index]
    if np.linalg.norm(before) < 1e-6 or np.linalg.norm(after) < 1e-6:
        return 0.0
    a0 = math.atan2(before[1], before[0])
    a1 = math.atan2(after[1], after[0])
    return abs((a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi)
