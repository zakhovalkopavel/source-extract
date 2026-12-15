"""
source_extract.diagrams.tracing.curve_constructor — Stroke points → critical anchors → fitted spans.
"""
from __future__ import annotations

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.models.binary_calibration import BinaryCalibration
from source_extract.diagrams.models.constructed_curve import ConstructedCurve
from source_extract.diagrams.tracing.critical_point_finder import find_critical_points
from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit, fit_curve_segment
from source_extract.diagrams.tracing.curve_span_fitter import fit_printed_span
from source_extract.diagrams.tracing.trim_axis_run import trim_axis_run


def construct_curve(
    pixels: list[tuple[float, float]],
    calibration: BinaryCalibration,
    start: tuple[float, float],
    end: tuple[float, float],
    mask=None,
    origin: tuple[float, float] = (0.0, 0.0),
) -> ConstructedCurve:
    """Extracted stroke → anchors at the ends and at inflections and corners → one fit per span."""
    stroke = list(pixels)
    if len(stroke) < 2:
        stroke = [calibration.to_pixel(*start), calibration.to_pixel(*end)]
    stroke, start_drawn, end_drawn = _curve_ends(stroke, calibration, start, end)
    trimmed = trim_axis_run(stroke, calibration)
    if trimmed[0] != stroke[0]:
        start_drawn = None
    if trimmed[-1] != stroke[-1]:
        end_drawn = None
    stroke = trimmed
    indices = find_critical_points(stroke)
    anchors = [_anchor(stroke[i], calibration, start_drawn if i == 0 else None, end_drawn if i == len(stroke) - 1 else None) for i in indices]
    points = [anchors[0]]
    fits = []
    display: list[tuple[float, float]] = []
    deviation = 0.0
    for anchor_index, (left, right) in enumerate(zip(indices, indices[1:])):
        span_points, span_fits = fit_printed_span(
            stroke[left:right + 1],
            (anchors[anchor_index][0], anchors[anchor_index][1]),
            (anchors[anchor_index + 1][0], anchors[anchor_index + 1][1]),
            calibration,
            mask,
            origin,
        )
        points.extend(span_points[1:])
        for fit in span_fits:
            fits.append(fit)
            deviation = max(deviation, float(fit["maxDeviation_px"]))
            piece = evaluate_fit(fit, calibration)
            display.extend(piece if not display else piece[1:])
    return ConstructedCurve(
        points=points,
        fits=fits,
        display_pixels=display,
        anchor_pixels=[calibration.to_pixel(p[0], p[1]) for p in points],
        max_deviation_px=deviation,
        manual=False,
    )


def construct_manual_curve(
    points: list[tuple[float, float]],
    calibration: BinaryCalibration,
) -> ConstructedCurve:
    """Hand-traced polyline: every clicked point stays an anchor; each span is at most cubic."""
    if len(points) < 2:
        raise ValueError("A manual curve needs at least two points")
    anchors = [[_round_wt(p[0]), _round_t(p[1])] for p in points]
    fits = []
    display: list[tuple[float, float]] = []
    deviation = 0.0
    for start, end in zip(anchors, anchors[1:]):
        stroke = [calibration.to_pixel(start[0], start[1]), calibration.to_pixel(end[0], end[1])]
        fit = fit_curve_segment(
            stroke,
            (start[0], start[1]),
            (end[0], end[1]),
            calibration,
            max_degree=int(CURVE_FIT["maxManualDegree"]),
            manual=True,
        )
        fits.append(fit)
        deviation = max(deviation, float(fit["maxDeviation_px"]))
        piece = evaluate_fit(fit, calibration)
        display.extend(piece if not display else piece[1:])
    return ConstructedCurve(
        points=anchors,
        fits=fits,
        display_pixels=display,
        anchor_pixels=[calibration.to_pixel(p[0], p[1]) for p in anchors],
        max_deviation_px=deviation,
        manual=True,
    )


def evaluate_constructed_curve(fits: list[dict], calibration: BinaryCalibration) -> list[tuple[float, float]]:
    """Page pixels of the stored fits, joined at the anchors."""
    display: list[tuple[float, float]] = []
    for fit in fits:
        piece = evaluate_fit(fit, calibration)
        display.extend(piece if not display else piece[1:])
    return display


def _curve_ends(stroke, calibration, start, end):
    """Pin a drawn end to its label only when the label already lies on that end."""
    limit = float(CURVE_FIT["tolerancePx"])
    start_px = calibration.to_pixel(*start)
    end_px = calibration.to_pixel(*end)
    start_drawn = None
    end_drawn = None
    if _gap(stroke[0], start_px) <= limit:
        stroke[0] = start_px
        start_drawn = start
    if _gap(stroke[-1], end_px) <= limit:
        stroke[-1] = end_px
        end_drawn = end
    return stroke, start_drawn, end_drawn


def _gap(a, b) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


def _anchor(pixel, calibration, start, end) -> list[float]:
    if start is not None:
        return [_round_wt(start[0]), _keep_label(_round_t(start[1]))]
    if end is not None:
        return [_round_wt(end[0]), _keep_label(_round_t(end[1]))]
    wt, temp = calibration.to_data(*pixel)
    return [_round_wt(wt), _round_t(temp)]


def _round_wt(value: float) -> float:
    return round(float(value), 1)


def _round_t(value: float) -> float:
    return round(float(value), 1)


def _keep_label(value: float) -> float | int:
    number = float(value)
    return int(number) if number.is_integer() else number
