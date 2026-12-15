"""Rebuild liquidus fits after an anchor is deleted."""
from __future__ import annotations

from typing import Any

from source_extract.diagrams.tracing.curve_constructor import construct_manual_curve
from source_extract.diagrams.tracing.curve_span_fitter import fit_printed_span
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_stroke_trace import scan_mask, trace_printed_span

_SAME = 1e-6


def fits_after_delete(
    session: dict[str, Any],
    old_points: list[tuple],
    old_fits: list,
    points: list,
) -> list[dict[str, Any]] | None:
    """Keep spans whose ends did not change; refit each joined span on the printed stroke."""
    remaining = [
        tuple(point[:2])
        for point in points
        if isinstance(point, (list, tuple)) and len(point) >= 2
    ]
    if len(remaining) < 2:
        return []
    if len(old_fits) != max(len(old_points) - 1, 0):
        return None
    axes = axes_from_digitization(session.get("draft") or {})
    if axes is None:
        return None
    fits: list[dict[str, Any]] = []
    for start, end in zip(remaining, remaining[1:]):
        kept = _kept_span(old_points, old_fits, start, end)
        if kept is not None:
            fits.append(kept)
            continue
        stroke = trace_printed_span(session, axes.to_pixel(*start), axes.to_pixel(*end))
        if len(stroke) < 2:
            return None
        mask, origin = scan_mask(session)
        _span_points, span_fits = fit_printed_span(stroke, start, end, axes, mask, origin)
        if len(span_fits) != 1:
            return None
        fits.extend(span_fits)
    return fits


def _kept_span(old_points, old_fits, start, end):
    for index, fit in enumerate(old_fits):
        if not isinstance(fit, dict):
            continue
        if _same(old_points[index], start) and _same(old_points[index + 1], end):
            return fit
    return None


def _same(left, right) -> bool:
    return abs(float(left[0]) - float(right[0])) < _SAME and abs(float(left[1]) - float(right[1])) < _SAME


def refresh_liquidus_fits(session: dict[str, Any], branch: dict[str, Any]) -> None:
    """Refit each remaining span on the printed stroke and split a span that leaves the stroke."""
    points = [tuple(p) for p in branch.get("points") or [] if isinstance(p, (list, tuple)) and len(p) >= 2]
    if len(points) < 2:
        branch.pop("fits", None)
        return
    axes = axes_from_digitization(session.get("draft") or {})
    if axes is None:
        return
    printed = _printed_fits(session, points, axes)
    if printed is not None:
        branch["points"] = printed[0]
        branch["fits"] = printed[1]
        branch["construction"] = "stroke"
        return
    built = construct_manual_curve(points, axes)
    branch["points"] = built.points
    branch["fits"] = built.fits
    branch["construction"] = "manual"


def _printed_fits(session, points, axes):
    rebuilt = [[float(points[0][0]), float(points[0][1])]]
    fits: list[dict[str, Any]] = []
    mask, origin = scan_mask(session)
    for start, end in zip(points, points[1:]):
        stroke = trace_printed_span(session, axes.to_pixel(*start), axes.to_pixel(*end))
        if len(stroke) < 2:
            return None
        span_points, span_fits = fit_printed_span(stroke, start, end, axes, mask, origin)
        rebuilt.extend([[point[0], point[1]] for point in span_points[1:]])
        fits.extend(span_fits)
    return rebuilt, fits
