"""Give liquidus anchors that share one coordinate a single point."""

from __future__ import annotations

from typing import Any

from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.contour_point_helpers import POINT_COALESCE_RADIUS_PX
from source_extract.review.liquidus_move_refit import refit_moved_liquidus


def coalesce_liquidus_junctions(session: dict[str, Any]) -> bool:
    """Snap every near liquidus anchor onto one coordinate. Returns True if the draft changed."""
    draft = session.get("draft") or {}
    axes = axes_from_digitization(draft)
    if axes is None:
        return False
    origin = _origin(session)
    anchors = _anchors(draft, axes, origin)
    if len(anchors) < 2:
        return False
    changed = False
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
    if _drop_repeated_anchors(draft):
        changed = True
    if not changed:
        return False
    for branch in draft.get("liquidus") or []:
        refit_moved_liquidus(session, branch)
    return True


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


def _same_point(left, right) -> bool:
    if not isinstance(left, (list, tuple)) or not isinstance(right, (list, tuple)):
        return False
    if len(left) < 2 or len(right) < 2:
        return False
    return float(left[0]) == float(right[0]) and float(left[1]) == float(right[1])


def _origin(session: dict[str, Any]) -> tuple[float, float]:
    origin = (session.get("image") or {}).get("pageOrigin") or [0.0, 0.0]
    return float(origin[0]), float(origin[1])
