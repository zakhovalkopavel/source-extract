"""Refit a changed liquidus span on the printed stroke."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.detection.ink_mask import ink_mask
from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
from source_extract.diagrams.tracing.curve_span_fitter import fit_printed_span
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_curve_refresh import refresh_liquidus_fits
from source_extract.review.liquidus_stroke_trace import scan_mask, trace_printed_span

_ANCHOR_EPS = 0.05


def refit_moved_liquidus(session: dict[str, Any], branch: dict[str, Any]) -> None:
    """Refit each span whose anchors moved, using the printed stroke between the new ends."""
    points = [
        (float(point[0]), float(point[1]))
        for point in branch.get("points") or []
        if isinstance(point, (list, tuple)) and len(point) >= 2
    ]
    fits = list(branch.get("fits") or [])
    if len(points) < 2 or len(fits) != len(points) - 1:
        refresh_liquidus_fits(session, branch)
        return
    axes = axes_from_digitization(session.get("draft") or {})
    if axes is None:
        return
    updated_points: list[tuple[float, float]] = [points[0]]
    updated: list[dict[str, Any]] = []
    for index, fit in enumerate(fits):
        start = points[index]
        end = points[index + 1]
        old_start = _anchor(fit.get("from"))
        old_end = _anchor(fit.get("to"))
        if old_start is None or old_end is None or (_same(start, old_start) and _same(end, old_end)):
            updated_points.append(end)
            updated.append(fit)
            continue
        printed = _printed_span(session, axes, start, end)
        if printed is None:
            refresh_liquidus_fits(session, branch)
            return
        span_points, span_fits = printed
        updated_points.extend(span_points[1:])
        updated.extend(span_fits)
    branch["points"] = [[point[0], point[1]] for point in updated_points]
    branch["fits"] = updated
    branch["construction"] = "stroke"


def refit_offstroke_liquidus(session: dict[str, Any]) -> bool:
    """Refit spans whose stored curve has left the printed stroke."""
    draft = session.get("draft") or {}
    axes = axes_from_digitization(draft)
    mask, origin = _scan(session)
    if axes is None or mask is None:
        return False
    changed = False
    limit = float(CURVE_FIT["tolerancePx"])
    for branch in draft.get("liquidus") or []:
        points = [
            (float(point[0]), float(point[1]))
            for point in branch.get("points") or []
            if isinstance(point, (list, tuple)) and len(point) >= 2
        ]
        fits = list(branch.get("fits") or [])
        if len(points) < 2 or len(fits) != len(points) - 1:
            continue
        updated: list[dict[str, Any]] = []
        branch_changed = False
        for index, fit in enumerate(fits):
            stored_gap = _fit_gap(fit, axes, mask, origin)
            if stored_gap <= limit:
                updated.append(fit)
                continue
            printed = _printed_span(session, axes, points[index], points[index + 1])
            if printed is None or len(printed[1]) != 1 or _fit_gap(printed[1][0], axes, mask, origin) >= stored_gap:
                updated.append(fit)
                continue
            updated.append(printed[1][0])
            branch_changed = True
        if branch_changed:
            branch["fits"] = updated
            branch["construction"] = "stroke"
            changed = True
    return changed


def _printed_span(session, axes, start, end):
    stroke = trace_printed_span(session, axes.to_pixel(*start), axes.to_pixel(*end))
    if len(stroke) < 2:
        return None
    mask, origin = scan_mask(session)
    return fit_printed_span(stroke, start, end, axes, mask, origin)


def _fit_gap(fit, axes, mask, origin) -> float:
    samples = evaluate_fit(fit, axes)
    if not samples:
        return 0.0
    worst = 0.0
    for px, py in samples:
        gap = _ink_gap(mask, px - origin[0], py - origin[1])
        if gap > worst:
            worst = gap
    return worst


def _ink_gap(mask: np.ndarray, x: float, y: float) -> float:
    ix = int(round(x))
    iy = int(round(y))
    if 0 <= iy < mask.shape[0] and 0 <= ix < mask.shape[1] and mask[iy, ix]:
        return 0.0
    radius = int(math.ceil(float(CURVE_FIT["tolerancePx"]))) + 8
    x0 = max(0, ix - radius)
    y0 = max(0, iy - radius)
    x1 = min(mask.shape[1], ix + radius + 1)
    y1 = min(mask.shape[0], iy + radius + 1)
    rows, cols = np.where(mask[y0:y1, x0:x1])
    if len(cols) == 0:
        return float(radius + 1)
    return float(np.hypot(cols + x0 - x, rows + y0 - y).min())


def _scan(session: dict[str, Any]) -> tuple[np.ndarray | None, tuple[float, float]]:
    image = session.get("image") or {}
    path = image.get("path")
    origin_raw = image.get("pageOrigin") or [0.0, 0.0]
    origin = (float(origin_raw[0]), float(origin_raw[1]))
    if not path or not Path(path).is_file():
        return None, origin
    grey = np.asarray(Image.open(path).convert("L"))
    return ink_mask(grey), origin


def _anchor(raw: Any) -> tuple[float, float] | None:
    if not isinstance(raw, (list, tuple)) or len(raw) < 2:
        return None
    return float(raw[0]), float(raw[1])


def _same(left: tuple[float, float], right: tuple[float, float]) -> bool:
    return abs(left[0] - right[0]) <= _ANCHOR_EPS and abs(left[1] - right[1]) <= _ANCHOR_EPS
