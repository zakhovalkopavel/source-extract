"""Seed a binary liquidus branch from image-pixel waypoints (aqueous freezing / boiling)."""

from __future__ import annotations

from typing import Any, Literal

from source_extract.diagrams.tracing.curve_constructor import construct_manual_curve
from source_extract.review.binary_axes import axes_from_digitization, is_binary_draft
from source_extract.review.liquidus_curve_refresh import fits_after_delete, refresh_liquidus_fits
from source_extract.review.liquidus_junction_coalesce import invariant_data_point
from source_extract.review.contour_meta import _reindex_provenance
from source_extract.review.session_persist import _push_undo, save_session

LiquidusSeedKind = Literal["freezing", "boiling"]
BOILING_PHASE = "boiling"


def add_liquidus(
    session: dict[str, Any],
    *,
    kind: LiquidusSeedKind,
    phase: str | None,
    image_waypoints: list[list[float]],
) -> dict[str, Any]:
    """Append one ``liquidus[]`` branch from ≥2 crop pixels.

    Water–salt diagrams use two seed kinds: **freezing** (solid phase along SLE)
    and **boiling** (``phase: boiling`` on VLE). Points are stored as
    ``[wt% x-component, °C]`` via the calibrated binary axes.
    """
    if len(image_waypoints) < 2:
        raise ValueError("Need at least 2 waypoints to seed a liquidus branch")
    draft = session.get("draft") or {}
    if not is_binary_draft(draft):
        raise ValueError("Liquidus seed is only for binary diagrams")
    if kind not in ("freezing", "boiling"):
        raise ValueError("kind must be freezing or boiling")

    resolved = _resolved_phase(kind, phase)
    axes = axes_from_digitization(draft)
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze first")

    origin = session["image"]["pageOrigin"]
    points: list[tuple[float, float]] = []
    for wp in image_waypoints:
        page_x = float(wp[0]) + float(origin[0])
        page_y = float(wp[1]) + float(origin[1])
        wt, temp = axes.to_data(page_x, page_y)
        points.append((wt, temp))
    built = construct_manual_curve(points, axes)

    _push_undo(session)
    branch = {
        "phase": resolved,
        "from": None,
        "to": None,
        "status": "extracted",
        "points": built.points,
        "fits": built.fits,
        "construction": "manual",
        "notes": f"user-seeded {kind} branch",
    }
    draft.setdefault("liquidus", []).append(branch)
    if resolved not in draft.setdefault("phases", []):
        draft["phases"].append(resolved)
    idx = len(draft["liquidus"]) - 1
    session.setdefault("provenance", {}).setdefault("liquidus", {})[str(idx)] = "user"
    session["_lastLiquidusBuild"] = {"index": idx, "kind": kind, "phase": resolved}
    save_session(session)
    return session


def delete_liquidus_points(
    session: dict[str, Any],
    *,
    contour_index: int,
    point_indices: list[int],
) -> None:
    """Drop vertices from one liquidus branch. Caller owns the undo step.

    A branch with fewer than two remaining points is removed entirely.
    """
    curves = session["draft"].setdefault("liquidus", [])
    if contour_index < 0 or contour_index >= len(curves):
        return
    points = list(curves[contour_index].get("points") or [])
    drop = sorted({int(i) for i in point_indices if 0 <= int(i) < len(points)}, reverse=True)
    if len(points) - len(drop) < 2:
        if _keep_junction_end(session, curves[contour_index], drop):
            return
        del curves[contour_index]
        provenance = session.setdefault("provenance", {})
        provenance["liquidus"] = _reindex_provenance(
            provenance.get("liquidus", {}), contour_index
        )
        return
    old_points = [tuple(point[:2]) for point in points if isinstance(point, (list, tuple)) and len(point) >= 2]
    old_fits = list(curves[contour_index].get("fits") or [])
    for pi in drop:
        del points[pi]
    curves[contour_index]["points"] = points
    kept = fits_after_delete(session, old_points, old_fits, points)
    if kept is None:
        refresh_liquidus_fits(session, curves[contour_index])
    else:
        curves[contour_index]["fits"] = kept
        curves[contour_index]["construction"] = "stroke"
    session.setdefault("provenance", {}).setdefault("liquidus", {})[str(contour_index)] = "user"


def _keep_junction_end(session: dict[str, Any], branch: dict[str, Any], drop: list[int]) -> bool:
    """Keep a two-point section when the deleted end is the named junction."""
    points = list(branch.get("points") or [])
    if len(points) != 2 or len(drop) != 1:
        return False
    axes = axes_from_digitization(session.get("draft") or {})
    if axes is None:
        return False
    index = drop[0]
    junction_id = branch.get("to") if index == len(points) - 1 else branch.get("from")
    invariant = next(
        (inv for inv in session["draft"].get("invariantPoints") or [] if inv.get("id") == junction_id),
        None,
    )
    if invariant is None:
        return False
    point = invariant_data_point(invariant, axes)
    if point is None:
        return False
    old_points = [tuple(item[:2]) for item in points if isinstance(item, (list, tuple)) and len(item) >= 2]
    old_fits = list(branch.get("fits") or [])
    points[index] = list(point)
    branch["points"] = points
    kept = fits_after_delete(session, old_points, old_fits, points)
    if kept is None:
        refresh_liquidus_fits(session, branch)
    else:
        branch["fits"] = kept
        branch["construction"] = "stroke"
    session.setdefault("provenance", {}).setdefault("liquidus", {})[
        str(session["draft"]["liquidus"].index(branch))
    ] = "user"
    return True


def delete_liquidus(session: dict[str, Any], *, contour_index: int) -> dict[str, Any]:
    """Remove one ``liquidus[]`` branch and reindex provenance."""
    _push_undo(session)
    curves = session["draft"].setdefault("liquidus", [])
    if contour_index < 0 or contour_index >= len(curves):
        raise IndexError(f"Liquidus index {contour_index} out of range")
    del curves[contour_index]
    provenance = session.setdefault("provenance", {})
    provenance["liquidus"] = _reindex_provenance(provenance.get("liquidus", {}), contour_index)
    save_session(session)
    return session


def _resolved_phase(kind: LiquidusSeedKind, phase: str | None) -> str:
    if kind == "boiling":
        return BOILING_PHASE
    name = (phase or "").strip()
    if not name or name == BOILING_PHASE:
        raise ValueError("Freezing seed needs a solid phase (ice or hydrate)")
    return name
