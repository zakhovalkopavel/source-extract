"""
source_extract.diagrams.tracing.printed_stroke_offset — Printed-stroke thickness and outside-edge offset.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.models.binary_calibration import BinaryCalibration


def line_thickness(
    centre: list[tuple[float, float]],
    mask: np.ndarray | None,
    origin: tuple[float, float] = (0.0, 0.0),
) -> float:
    """Median printed width along the average centre line, in pixels."""
    if mask is None or len(centre) < 3:
        return float(CURVE_FIT["fallbackThicknessPx"])
    pts = np.asarray([(x - origin[0], y - origin[1]) for x, y in centre], float)
    widths: list[float] = []
    for i in range(2, len(pts) - 2):
        tangent = pts[i + 2] - pts[i - 2]
        length = float(np.linalg.norm(tangent))
        if length < 1e-6:
            continue
        normal = np.array([-tangent[1], tangent[0]], float) / length
        width = 0.0
        for sign in (-1.0, 1.0):
            dist = 0.0
            for step in range(1, 24):
                x = int(round(pts[i, 0] + sign * normal[0] * step))
                y = int(round(pts[i, 1] + sign * normal[1] * step))
                if not (0 <= y < mask.shape[0] and 0 <= x < mask.shape[1]) or not bool(mask[y, x]):
                    break
                dist = float(step)
            width += dist
        if width > 0.0:
            widths.append(width)
    if not widths:
        return float(CURVE_FIT["fallbackThicknessPx"])
    return max(float(np.median(widths)), float(CURVE_FIT["fallbackThicknessPx"]))


def outside_edge_offset(
    fit: dict,
    centre: list[tuple[float, float]],
    calibration: BinaryCalibration,
    mask: np.ndarray | None,
    origin: tuple[float, float] = (0.0, 0.0),
) -> float:
    """Largest distance from the fitted curve to the printed stroke edge."""
    from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit

    samples = evaluate_fit(fit, calibration)
    if not samples:
        return 0.0
    if mask is None:
        return _centre_offset(samples, centre)
    worst = 0.0
    reach = int(np.ceil(float(CURVE_FIT["splitOffsetThickness"]) * 24.0))
    centre_gaps = [
        _ink_gap(mask, px - origin[0], py - origin[1], reach) for px, py in centre
    ]
    for px, py in samples:
        gap = _ink_gap(mask, px - origin[0], py - origin[1], reach)
        if centre:
            nearest = min(
                range(len(centre)),
                key=lambda i: (centre[i][0] - px) ** 2 + (centre[i][1] - py) ** 2,
            )
            gap = max(0.0, gap - centre_gaps[nearest])
        worst = max(worst, gap)
    return worst


def _centre_offset(samples: list[tuple[float, float]], centre: list[tuple[float, float]]) -> float:
    if not centre:
        return 0.0
    if len(centre) == 1:
        pts = np.asarray(centre, float)
        return max(float(np.hypot(px - pts[0, 0], py - pts[0, 1])) for px, py in samples)
    pts = np.asarray(samples, float)
    best = np.full(len(pts), np.inf)
    for a, b in zip(centre, centre[1:]):
        start = np.asarray(a, float)
        span = np.asarray(b, float) - start
        length = float(span @ span)
        if length < 1e-12:
            dist = np.linalg.norm(pts - start, axis=1)
        else:
            t = np.clip(((pts - start) @ span) / length, 0.0, 1.0)
            dist = np.linalg.norm(pts - (start + t[:, None] * span), axis=1)
        best = np.minimum(best, dist)
    return float(best.max()) if len(best) else 0.0


def _ink_gap(mask: np.ndarray, x: float, y: float, reach: int) -> float:
    ix = int(round(x))
    iy = int(round(y))
    if 0 <= iy < mask.shape[0] and 0 <= ix < mask.shape[1] and bool(mask[iy, ix]):
        return 0.0
    x0 = max(0, ix - reach)
    y0 = max(0, iy - reach)
    x1 = min(mask.shape[1], ix + reach + 1)
    y1 = min(mask.shape[0], iy + reach + 1)
    rows, cols = np.where(mask[y0:y1, x0:x1])
    if len(cols) == 0:
        return float(reach + 1)
    return float(np.hypot(cols + x0 - x, rows + y0 - y).min())
