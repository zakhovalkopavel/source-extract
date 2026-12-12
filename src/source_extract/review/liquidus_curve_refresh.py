"""Rebuild liquidus fits after an anchor is deleted."""
from __future__ import annotations

from typing import Any

from source_extract.diagrams.tracing.curve_constructor import construct_manual_curve
from source_extract.review.binary_axes import axes_from_digitization


def refresh_liquidus_fits(session: dict[str, Any], branch: dict[str, Any]) -> None:
    """Refit the spans between the remaining anchors. Automatic spans are not split again."""
    points = [tuple(p) for p in branch.get("points") or [] if isinstance(p, (list, tuple)) and len(p) >= 2]
    if len(points) < 2:
        branch.pop("fits", None)
        return
    axes = axes_from_digitization(session.get("draft") or {})
    if axes is None:
        return
    built = construct_manual_curve(points, axes)
    branch["points"] = built.points
    branch["fits"] = built.fits
    branch["construction"] = "manual"
