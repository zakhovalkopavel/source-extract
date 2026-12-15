"""
source_extract.diagrams.tracing.curve_span_fitter — Fit one printed span and split it when the curve leaves the stroke.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.models.binary_calibration import BinaryCalibration
from source_extract.diagrams.tracing.average_line_filter import filter_average_line
from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit, fit_curve_segment
from source_extract.diagrams.tracing.printed_stroke_offset import line_thickness, outside_edge_offset


def fit_printed_span(
    stroke: list[tuple[float, float]],
    start: tuple[float, float],
    end: tuple[float, float],
    calibration: BinaryCalibration,
    mask=None,
    origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[list[list[float]], list[dict]]:
    """Anchors and fits for one span. A large outside-edge offset splits the span."""
    return _fit_span(filter_average_line(list(stroke)), start, end, calibration, mask, origin, 0)


def _fit_span(stroke, start, end, calibration, mask, origin, depth: int):
    samples = list(stroke) if len(stroke) >= 2 else [calibration.to_pixel(*start), calibration.to_pixel(*end)]
    fit = fit_curve_segment(
        samples,
        start,
        end,
        calibration,
        max_degree=int(CURVE_FIT["maxAutoDegree"]),
        mask=mask,
        origin=origin,
    )
    thickness = line_thickness(samples, mask, origin)
    offset = outside_edge_offset(fit, samples, calibration, mask, origin)
    limit = float(CURVE_FIT["splitOffsetThickness"]) * thickness
    if (
        offset <= limit
        or depth >= int(CURVE_FIT["maxSplits"])
        or len(samples) < 4
    ):
        return [[start[0], start[1]], [end[0], end[1]]], [fit]
    split = _split_index(samples, fit, calibration, mask, origin)
    if split is None:
        return [[start[0], start[1]], [end[0], end[1]]], [fit]
    middle = _anchor(samples[split], calibration)
    left_points, left_fits = _fit_span(samples[: split + 1], start, middle, calibration, mask, origin, depth + 1)
    right_points, right_fits = _fit_span(samples[split:], middle, end, calibration, mask, origin, depth + 1)
    return left_points + right_points[1:], left_fits + right_fits


def _split_index(samples, fit, calibration, mask, origin) -> int | None:
    curve = evaluate_fit(fit, calibration)
    if not curve:
        return None
    worst_i = 0
    worst = -1.0
    for index, pixel in enumerate(curve):
        gap = _sample_gap(pixel, samples, mask, origin)
        if gap > worst:
            worst = gap
            worst_i = index
    target = curve[worst_i]
    centre = min(range(len(samples)), key=lambda i: _gap(samples[i], target))
    min_span = float(CURVE_FIT["minSpanPx"])
    if centre <= 0 or centre >= len(samples) - 1:
        return None
    if _path_length(samples[: centre + 1]) < min_span or _path_length(samples[centre:]) < min_span:
        return None
    return centre


def _sample_gap(pixel, samples, mask, origin) -> float:
    if mask is None:
        pts = np.asarray(samples, float)
        return float(np.min(np.hypot(pts[:, 0] - pixel[0], pts[:, 1] - pixel[1])))
    x = pixel[0] - origin[0]
    y = pixel[1] - origin[1]
    ix, iy = int(round(x)), int(round(y))
    if 0 <= iy < mask.shape[0] and 0 <= ix < mask.shape[1] and bool(mask[iy, ix]):
        return 0.0
    pts = np.asarray(samples, float)
    return float(np.min(np.hypot(pts[:, 0] - pixel[0], pts[:, 1] - pixel[1])))


def _anchor(pixel, calibration: BinaryCalibration) -> tuple[float, float]:
    wt, temp = calibration.to_data(*pixel)
    return round(float(wt), 1), round(float(temp), 1)


def _path_length(points: list[tuple[float, float]]) -> float:
    if len(points) < 2:
        return 0.0
    pts = np.asarray(points, float)
    return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())


def _gap(a, b) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
