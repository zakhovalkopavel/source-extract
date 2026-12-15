"""Give liquidus anchors that share one coordinate a single point."""

from __future__ import annotations

from typing import Any

from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.contour_point_helpers import POINT_COALESCE_RADIUS_PX
from source_extract.review.liquidus_move_refit import refit_moved_liquidus


def coalesce_liquidus_junctions(session: dict[str, Any]) -> bool:
    """Snap section ends and near anchors onto one junction coordinate."""
    draft = session.get("draft") or {}
    axes = axes_from_digitization(draft)
    if axes is None:
        return _drop_short_branches(session)
    origin = _origin(session)
    changed = _snap_named_junctions(draft, axes)
    anchors = _anchors(draft, axes, origin)
    for cluster in _clusters(anchors):
        if len(cluster) < 2:
            continue
        canonical = min(cluster, key=lambda item: (item["branch"], item["point"]))
        point = [canonical["wt"], canonical["temp"]]
        for item in cluster:
            current = draft["liquidus"][item["branch"]]["points"][item["point"]]
            if _same_point(current, point):
                continue
            draft["liquidus"][item["branch"]]["points"][item["point"]] = list(point)
            changed = True
    if _snap_near_invariants(draft, axes, origin):
        changed = True
    if _drop_repeated_anchors(draft):
        changed = True
    if _drop_short_branches(session):
        changed = True
    if not changed:
        return False
    for branch in draft.get("liquidus") or []:
        refit_moved_liquidus(session, branch)
    return True


def invariant_data_point(inv: dict[str, Any], axes) -> list[float] | None:
    """Composition and temperature of one invariant, from its stored pixel when present."""
    src = (inv.get("sources") or [{}])[0]
    page = src.get("pixel")
    if isinstance(page, (list, tuple)) and len(page) == 2:
        wt, temp = axes.to_data(float(page[0]), float(page[1]))
        return [round(float(wt), 1), round(float(temp), 1)]
    wt = (inv.get("liquid_wt") or {}).get(axes.x_component)
    temp = inv.get("temperature_C")
    if wt is None or temp is None:
        return None
    return [round(float(wt), 1), round(float(temp), 1)]


def _snap_named_junctions(draft: dict[str, Any], axes) -> bool:
    junctions = {
        str(inv.get("id")): invariant_data_point(inv, axes)
        for inv in draft.get("invariantPoints") or []
        if inv.get("id")
    }
    changed = False
    for branch in draft.get("liquidus") or []:
        points = branch.get("points") or []
        if len(points) < 2:
            continue
        start = junctions.get(str(branch.get("from") or ""))
        end = junctions.get(str(branch.get("to") or ""))
        if start is not None and not _same_point(points[0], start):
            points[0] = list(start)
            changed = True
        if end is not None and not _same_point(points[-1], end):
            points[-1] = list(end)
            changed = True
    return changed


def _snap_near_invariants(draft: dict[str, Any], axes, origin: tuple[float, float]) -> bool:
    junctions = []
    for inv in draft.get("invariantPoints") or []:
        point = invariant_data_point(inv, axes)
        if point is None:
            continue
        page = axes.to_pixel(float(point[0]), float(point[1]))
        junctions.append((point, float(page[0]) - origin[0], float(page[1]) - origin[1]))
    if not junctions:
        return False
    radius2 = POINT_COALESCE_RADIUS_PX * POINT_COALESCE_RADIUS_PX
    changed = False
    for branch in draft.get("liquidus") or []:
        for index, current in enumerate(branch.get("points") or []):
            if not isinstance(current, (list, tuple)) or len(current) < 2:
                continue
            page = axes.to_pixel(float(current[0]), float(current[1]))
            x = float(page[0]) - origin[0]
            y = float(page[1]) - origin[1]
            for point, jx, jy in junctions:
                if (x - jx) ** 2 + (y - jy) ** 2 > radius2 or _same_point(current, point):
                    continue
                branch["points"][index] = list(point)
                changed = True
                break
    return changed


def _anchors(draft: dict[str, Any], axes, origin: tuple[float, float]) -> list[dict[str, Any]]:
    anchors: list[dict[str, Any]] = []
    for branch_index, branch in enumerate(draft.get("liquidus") or []):
        for point_index, point in enumerate(branch.get("points") or []):
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                continue
            page = axes.to_pixel(float(point[0]), float(point[1]))
            anchors.append(
                {
                    "branch": branch_index,
                    "point": point_index,
                    "wt": float(point[0]),
                    "temp": float(point[1]),
                    "x": float(page[0]) - origin[0],
                    "y": float(page[1]) - origin[1],
                }
            )
    return anchors


def _clusters(anchors: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    parent = list(range(len(anchors)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    radius2 = POINT_COALESCE_RADIUS_PX * POINT_COALESCE_RADIUS_PX
    for left in range(len(anchors)):
        for right in range(left + 1, len(anchors)):
            dx = anchors[left]["x"] - anchors[right]["x"]
            dy = anchors[left]["y"] - anchors[right]["y"]
            if dx * dx + dy * dy <= radius2:
                parent[find(right)] = find(left)
    groups: dict[int, list[dict[str, Any]]] = {}
    for index, anchor in enumerate(anchors):
        groups.setdefault(find(index), []).append(anchor)
    return list(groups.values())


def _drop_repeated_anchors(draft: dict[str, Any]) -> bool:
    changed = False
    for branch in draft.get("liquidus") or []:
        points = list(branch.get("points") or [])
        fits = list(branch.get("fits") or [])
        keep: list[int] = []
        for index, point in enumerate(points):
            if keep and _same_point(points[keep[-1]], point):
                continue
            keep.append(index)
        if len(keep) == len(points):
            continue
        changed = True
        branch["points"] = [points[index] for index in keep]
        if fits and len(fits) == len(points) - 1:
            branch["fits"] = [fits[keep[index + 1] - 1] for index in range(len(keep) - 1)]
    return changed


def _drop_short_branches(session: dict[str, Any]) -> bool:
    """Remove a section whose merged ends left one anchor and no span."""
    draft = session.get("draft") or {}
    branches = list(draft.get("liquidus") or [])
    kept: list[tuple[int, dict[str, Any]]] = []
    for index, branch in enumerate(branches):
        points = [
            point
            for point in branch.get("points") or []
            if isinstance(point, (list, tuple)) and len(point) >= 2
        ]
        if len(points) >= 2:
            kept.append((index, branch))
    if len(kept) == len(branches):
        return False
    draft["liquidus"] = [branch for _index, branch in kept]
    provenance = session.setdefault("provenance", {})
    previous = provenance.get("liquidus") or {}
    provenance["liquidus"] = {
        str(new_index): previous[str(old_index)]
        for new_index, (old_index, _branch) in enumerate(kept)
        if str(old_index) in previous
    }
    return True


def _same_point(left, right) -> bool:
    if not isinstance(left, (list, tuple)) or not isinstance(right, (list, tuple)):
        return False
    if len(left) < 2 or len(right) < 2:
        return False
    return float(left[0]) == float(right[0]) and float(left[1]) == float(right[1])


def _origin(session: dict[str, Any]) -> tuple[float, float]:
    origin = (session.get("image") or {}).get("pageOrigin") or [0.0, 0.0]
    return float(origin[0]), float(origin[1])
