"""Move a binary invariant or liquidus anchor with the calibrated axes."""

from __future__ import annotations

from typing import Any, Sequence

from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.contour_point_helpers import POINT_COALESCE_RADIUS_PX
from source_extract.review.liquidus_move_refit import refit_moved_liquidus
from source_extract.review.nodes_attach import _page_to_image_pixel
from source_extract.review.round_plot_temperature import round_plot_temperature


def binary_landmarks(session: dict[str, Any]) -> list[dict[str, Any]]:
    """Invariants and liquidus anchors in image pixels."""
    draft = session["draft"]
    axes = _axes(session)
    origin = _origin(session)
    out: list[dict[str, Any]] = []
    for inv in draft.get("invariantPoints") or []:
        pixel = _invariant_image_pixel(inv, axes, origin)
        out.append(
            {
                "type": "invariant",
                "id": inv.get("id"),
                "x": float(pixel[0]),
                "y": float(pixel[1]),
            }
        )
    for index, branch in enumerate(draft.get("liquidus") or []):
        for point_index, point in enumerate(branch.get("points") or []):
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                continue
            page = axes.to_pixel(float(point[0]), float(point[1]))
            pixel = _page_to_image_pixel(page, page_origin=origin)
            out.append(
                {
                    "type": "vertex",
                    "kind": "liquidus",
                    "index": index,
                    "pointIndex": point_index,
                    "x": float(pixel[0]),
                    "y": float(pixel[1]),
                }
            )
    return out


def move_binary_invariant(
    session: dict[str, Any],
    *,
    point_id: str,
    image_pixel: Sequence[float],
) -> None:
    """Place one invariant at ``image_pixel`` and move anchors that shared its old pixel."""
    inv = _invariant(session, point_id)
    old = _invariant_image_pixel(inv, _axes(session), _origin(session))
    target = _snap_target(session, image_pixel, exclude={"type": "invariant", "id": point_id})
    _place_cluster(session, old, target)


def move_binary_liquidus_vertex(
    session: dict[str, Any],
    *,
    contour_index: int,
    point_index: int,
    image_pixel: Sequence[float],
) -> None:
    """Place one liquidus anchor at ``image_pixel`` and move points that shared its old pixel."""
    branches = session["draft"].get("liquidus") or []
    if contour_index < 0 or contour_index >= len(branches):
        raise IndexError(f"Liquidus index {contour_index} out of range")
    points = branches[contour_index].get("points") or []
    if point_index < 0 or point_index >= len(points):
        raise IndexError(f"Liquidus point {point_index} out of range")
    axes = _axes(session)
    origin = _origin(session)
    point = points[point_index]
    page = axes.to_pixel(float(point[0]), float(point[1]))
    old = _page_to_image_pixel(page, page_origin=origin)
    target = _snap_target(
        session,
        image_pixel,
        exclude={"type": "vertex", "kind": "liquidus", "index": contour_index, "pointIndex": point_index},
    )
    _place_cluster(session, old, target)


def _axes(session: dict[str, Any]):
    axes = axes_from_digitization(session["draft"])
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze / pd-extract")
    return axes


def _origin(session: dict[str, Any]) -> tuple[float, float]:
    origin = session["image"]["pageOrigin"]
    return float(origin[0]), float(origin[1])


def _invariant(session: dict[str, Any], point_id: str) -> dict[str, Any]:
    for inv in session["draft"].get("invariantPoints") or []:
        if inv.get("id") == point_id:
            return inv
    raise KeyError(f"Invariant {point_id} not found")


def _invariant_image_pixel(inv: dict[str, Any], axes, origin: tuple[float, float]) -> list[float]:
    src = (inv.get("sources") or [{}])[0]
    page = src.get("pixel")
    if isinstance(page, (list, tuple)) and len(page) == 2:
        return _page_to_image_pixel(page, page_origin=origin)
    wt = float((inv.get("liquid_wt") or {}).get(axes.x_component, 0.0))
    temp = float(inv.get("temperature_C") or 0.0)
    return _page_to_image_pixel(axes.to_pixel(wt, temp), page_origin=origin)


def _snap_target(
    session: dict[str, Any],
    image_pixel: Sequence[float],
    *,
    exclude: dict[str, Any],
) -> list[float]:
    px, py = float(image_pixel[0]), float(image_pixel[1])
    radius2 = POINT_COALESCE_RADIUS_PX * POINT_COALESCE_RADIUS_PX
    best: tuple[list[float], float] | None = None
    for loc in binary_landmarks(session):
        if _same(loc, exclude):
            continue
        dx = float(loc["x"]) - px
        dy = float(loc["y"]) - py
        dist2 = dx * dx + dy * dy
        if dist2 <= radius2 and (best is None or dist2 < best[1]):
            best = ([float(loc["x"]), float(loc["y"])], dist2)
    if best is None:
        return [px, py]
    return best[0]


def _same(loc: dict[str, Any], exclude: dict[str, Any]) -> bool:
    if loc.get("type") != exclude.get("type"):
        return False
    if loc.get("type") == "invariant":
        return loc.get("id") == exclude.get("id")
    return (
        loc.get("kind") == exclude.get("kind")
        and int(loc.get("index", -1)) == int(exclude.get("index", -2))
        and int(loc.get("pointIndex", -1)) == int(exclude.get("pointIndex", -2))
    )


def _place_cluster(
    session: dict[str, Any],
    old_pixel: Sequence[float],
    new_pixel: Sequence[float],
) -> None:
    axes = _axes(session)
    origin = _origin(session)
    page = [float(new_pixel[0]) + origin[0], float(new_pixel[1]) + origin[1]]
    wt, temp = axes.to_data(page[0], page[1])
    radius2 = POINT_COALESCE_RADIUS_PX * POINT_COALESCE_RADIUS_PX
    touched: set[int] = set()
    for loc in binary_landmarks(session):
        dx = float(loc["x"]) - float(old_pixel[0])
        dy = float(loc["y"]) - float(old_pixel[1])
        if dx * dx + dy * dy > radius2:
            continue
        if loc.get("type") == "invariant":
            _write_invariant(session, str(loc["id"]), page, wt, temp, axes)
        elif loc.get("kind") == "liquidus":
            index = int(loc["index"])
            point_index = int(loc["pointIndex"])
            session["draft"]["liquidus"][index]["points"][point_index] = [round(wt, 1), round(temp, 1)]
            touched.add(index)
    for index in touched:
        refit_moved_liquidus(session, session["draft"]["liquidus"][index])
        session.setdefault("provenance", {}).setdefault("liquidus", {})[str(index)] = "user"


def _write_invariant(session, point_id, page, wt, temp, axes) -> None:
    inv = _invariant(session, point_id)
    other = round(100.0 - float(wt), 2)
    inv["liquid_wt"] = {
        axes.x_component: round(float(wt), 2),
        axes.other_component: other,
    }
    for name in session["draft"].get("components") or []:
        inv["liquid_wt"].setdefault(name, 0.0)
    inv["temperature_C"] = round_plot_temperature(temp)
    inv["status"] = "user"
    sources = inv.setdefault("sources", [{}])
    if not sources:
        sources.append({})
        inv["sources"] = sources
    sources[0]["pixel"] = [round(float(page[0]), 1), round(float(page[1]), 1)]
    session.setdefault("provenance", {}).setdefault("points", {})[point_id] = "user"
