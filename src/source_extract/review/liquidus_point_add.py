"""Add one anchor to a selected water-salt curve."""

from __future__ import annotations

import math
from typing import Any, Sequence

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit, fit_curve_segment
from source_extract.review.binary_axes import axes_from_digitization, is_binary_draft
from source_extract.review.liquidus_stroke_trace import snap_printed_pixel, trace_printed_span
from source_extract.review.nodes_attach import _page_to_image_pixel
from source_extract.review.session_persist import _push_undo, save_session


def add_liquidus_point(
    session: dict[str, Any],
    *,
    contour_index: int,
    image_pixel: Sequence[float],
) -> dict[str, Any]:
    """Insert the click between the two nearest anchors, or extend the nearer end."""
    if not is_binary_draft(session.get("draft")):
        raise ValueError("Liquidus add is only for binary diagrams")
    branches = session["draft"].get("liquidus") or []
    if contour_index < 0 or contour_index >= len(branches):
        raise IndexError(f"Liquidus index {contour_index} out of range")
    branch = branches[contour_index]
    handles = _handles(session, branch)
    if len(handles) < 1:
        raise ValueError("Liquidus curve has no anchors")
    _push_undo(session)
    image_pixel = snap_printed_pixel(session, image_pixel)
    insert_at = _insert_index(handles, image_pixel)
    axes = axes_from_digitization(session["draft"])
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze / pd-extract")
    origin = session["image"]["pageOrigin"]
    page = [float(image_pixel[0]) + float(origin[0]), float(image_pixel[1]) + float(origin[1])]
    wt, temp = axes.to_data(page[0], page[1])
    point = [round(float(wt), 1), round(float(temp), 1)]
    points = list(branch.get("points") or [])
    fits = list(branch.get("fits") or [])
    points.insert(insert_at, point)
    branch["points"] = points
    branch["fits"] = _fits_after_insert(session, fits, points, insert_at, axes)
    session.setdefault("provenance", {}).setdefault("liquidus", {})[str(contour_index)] = "user"
    save_session(session)
    return session


def _handles(session: dict[str, Any], branch: dict[str, Any]) -> list[list[float]]:
    axes = axes_from_digitization(session["draft"])
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze / pd-extract")
    origin = session["image"]["pageOrigin"]
    page_origin = (float(origin[0]), float(origin[1]))
    handles = []
    for point in branch.get("points") or []:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        page = axes.to_pixel(float(point[0]), float(point[1]))
        handles.append(_page_to_image_pixel(page, page_origin=page_origin))
    return handles


def _insert_index(handles: list[list[float]], pixel: Sequence[float]) -> int:
    if len(handles) == 1:
        return 1
    order = sorted(range(len(handles)), key=lambda index: _distance(handles[index], pixel))
    nearest, second = order[0], order[1]
    if _between(pixel, handles[nearest], handles[second]):
        return max(nearest, second)
    if nearest == 0:
        return 0
    if nearest == len(handles) - 1:
        return len(handles)
    return nearest + 1 if second < nearest else nearest


def _between(pixel: Sequence[float], start: Sequence[float], end: Sequence[float]) -> bool:
    dx = float(end[0]) - float(start[0])
    dy = float(end[1]) - float(start[1])
    span = dx * dx + dy * dy
    if span <= 1e-9:
        return False
    along = ((float(pixel[0]) - float(start[0])) * dx + (float(pixel[1]) - float(start[1])) * dy) / span
    return 0.0 < along < 1.0


def _distance(left: Sequence[float], right: Sequence[float]) -> float:
    return math.hypot(float(left[0]) - float(right[0]), float(left[1]) - float(right[1]))


def _fits_after_insert(session, fits, points, insert_at: int, axes) -> list[dict[str, Any]]:
    if insert_at == 0 or insert_at == len(points) - 1:
        start = tuple(points[0][:2]) if insert_at == 0 else tuple(points[-2][:2])
        end = tuple(points[1][:2]) if insert_at == 0 else tuple(points[-1][:2])
        added = _fit_printed_span(session, [], start, end, axes)
        return [added, *fits] if insert_at == 0 else [*fits, added]
    span = insert_at - 1
    old = fits[span] if span < len(fits) else None
    left = tuple(points[span][:2])
    middle = tuple(points[insert_at][:2])
    right = tuple(points[insert_at + 1][:2])
    stroke = evaluate_fit(old, axes) if isinstance(old, dict) else []
    split = _split_stroke(stroke, axes.to_pixel(*middle))
    return [
        *fits[:span],
        _fit_printed_span(session, split[0], left, middle, axes),
        _fit_printed_span(session, split[1], middle, right, axes),
        *fits[span + 1 :],
    ]


def _fit_printed_span(session, fallback, start, end, axes) -> dict[str, Any]:
    printed = trace_printed_span(session, axes.to_pixel(*start), axes.to_pixel(*end))
    return _fit_span(printed or fallback, start, end, axes)


def _fit_span(stroke, start, end, axes) -> dict[str, Any]:
    samples = list(stroke) if len(stroke) >= 2 else [axes.to_pixel(*start), axes.to_pixel(*end)]
    return fit_curve_segment(
        samples,
        start,
        end,
        axes,
        max_degree=int(CURVE_FIT["maxAutoDegree"]),
    )


def _split_stroke(stroke, middle_pixel):
    if len(stroke) < 2:
        return [middle_pixel], [middle_pixel]
    split = min(range(len(stroke)), key=lambda index: _distance(stroke[index], middle_pixel))
    left = [*stroke[: split + 1], middle_pixel]
    right = [middle_pixel, *stroke[split:]]
    return left, right
