"""Keep a moved liquidus span on its previous fitted shape."""

from __future__ import annotations

import math
from typing import Any

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit, fit_curve_segment
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_curve_refresh import refresh_liquidus_fits

_ANCHOR_EPS = 0.05


def refit_moved_liquidus(session: dict[str, Any], branch: dict[str, Any]) -> None:
    """Refit only the spans whose anchors moved, keeping the previous stroke shape."""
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
    updated: list[dict[str, Any]] = []
    for index, fit in enumerate(fits):
        start = points[index]
        end = points[index + 1]
        old_start = _anchor(fit.get("from"))
        old_end = _anchor(fit.get("to"))
        if old_start is None or old_end is None or (_same(start, old_start) and _same(end, old_end)):
            updated.append(fit)
            continue
        stroke = evaluate_fit(fit, axes)
        deformed = _deform(stroke, axes, old_start, old_end, start, end)
        updated.append(
            fit_curve_segment(
                deformed,
                start,
                end,
                axes,
                max_degree=int(CURVE_FIT["maxAutoDegree"]),
            )
        )
    branch["fits"] = updated


def _anchor(raw: Any) -> tuple[float, float] | None:
    if not isinstance(raw, (list, tuple)) or len(raw) < 2:
        return None
    return float(raw[0]), float(raw[1])


def _same(left: tuple[float, float], right: tuple[float, float]) -> bool:
    return abs(left[0] - right[0]) <= _ANCHOR_EPS and abs(left[1] - right[1]) <= _ANCHOR_EPS


def _deform(stroke, axes, old_start, old_end, new_start, new_end):
    if len(stroke) < 2:
        return [axes.to_pixel(*new_start), axes.to_pixel(*new_end)]
    old_a = axes.to_pixel(*old_start)
    old_b = axes.to_pixel(*old_end)
    new_a = axes.to_pixel(*new_start)
    new_b = axes.to_pixel(*new_end)
    shift_a = (new_a[0] - old_a[0], new_a[1] - old_a[1])
    shift_b = (new_b[0] - old_b[0], new_b[1] - old_b[1])
    lengths = [0.0]
    for previous, current in zip(stroke, stroke[1:]):
        lengths.append(lengths[-1] + math.hypot(current[0] - previous[0], current[1] - previous[1]))
    total = lengths[-1] or 1.0
    moved = []
    for pixel, distance in zip(stroke, lengths):
        fraction = distance / total
        moved.append(
            (
                pixel[0] + (1.0 - fraction) * shift_a[0] + fraction * shift_b[0],
                pixel[1] + (1.0 - fraction) * shift_a[1] + fraction * shift_b[1],
            )
        )
    moved[0] = new_a
    moved[-1] = new_b
    return moved
