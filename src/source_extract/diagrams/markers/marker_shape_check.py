"""source_extract.diagrams.markers.marker_shape_check — Reject a centre that is not the named shape."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.cross_shape_check import CrossShapeCheck
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder
from source_extract.diagrams.markers.open_ray_check import OpenRayCheck
from source_extract.diagrams.markers.plus_arm_check import PlusArmCheck
from source_extract.diagrams.markers.square_shape_check import SquareShapeCheck
from source_extract.diagrams.markers.triangle_shape_check import TriangleShapeCheck


class MarkerShapeCheck:
    """Accept a centre only when the local ink matches the series shape."""

    def __init__(self) -> None:
        self._circles = OpenCircleFinder()
        self._plus = PlusArmCheck()
        self._squares = SquareShapeCheck()
        self._triangles = TriangleShapeCheck()
        self._cross = CrossShapeCheck()
        self._rays = OpenRayCheck()

    def accepts(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        shape: MarkerShape,
        x_page: float,
        y_page: float,
        radius: int,
        template: np.ndarray | None = None,
    ) -> bool:
        if shape is MarkerShape.PLUS:
            return self._plus.accepts(gray, x_page, y_page)
        if shape is MarkerShape.OPEN_CIRCLE:
            return (
                self._rays.accepts(cleaned, x_page, y_page)
                and self._open_circle(cleaned, x_page, y_page, radius)
                and self._circles.compact(cleaned, x_page, y_page, radius)
            )
        if shape is MarkerShape.FILLED_CIRCLE:
            return self._centre_mean(cleaned, x_page, y_page) <= float(
                MARKER_READ_LIMITS["filled_centre_max"]
            ) and self._circles.compact(cleaned, x_page, y_page, radius)
        if shape is MarkerShape.OPEN_SQUARE:
            return self._squares.accepts_open(cleaned, x_page, y_page, radius)
        if shape is MarkerShape.FILLED_SQUARE:
            return self._squares.accepts_filled(cleaned, x_page, y_page, radius)
        if shape is MarkerShape.OPEN_TRIANGLE:
            return self._rays.accepts(cleaned, x_page, y_page) and self._triangles.accepts(
                cleaned, x_page, y_page, radius, False, False
            )
        if shape is MarkerShape.FILLED_TRIANGLE:
            return self._triangles.accepts(cleaned, x_page, y_page, radius, True, False)
        if shape is MarkerShape.OPEN_INVERTED_TRIANGLE:
            return self._rays.accepts(cleaned, x_page, y_page) and self._triangles.accepts(
                cleaned, x_page, y_page, radius, False, True
            )
        if shape is MarkerShape.FILLED_INVERTED_TRIANGLE:
            return self._triangles.accepts(cleaned, x_page, y_page, radius, True, True)
        return self._cross.accepts(cleaned, x_page, y_page, radius, template)

    def _open_circle(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        low = int(MARKER_READ_LIMITS["open_circle_min_radius_px"])
        high = int(MARKER_READ_LIMITS["open_circle_max_radius_px"])
        for trial in range(low, high + 1):
            if self._circles.ring_ok(cleaned, x_page, y_page, trial):
                return True
        return self._circles.ring_ok(cleaned, x_page, y_page, radius)

    def _centre_mean(self, cleaned: np.ndarray, x_page: float, y_page: float) -> float:
        xi = int(round(x_page))
        yi = int(round(y_page))
        y0 = max(0, yi - 1)
        x0 = max(0, xi - 1)
        y1 = min(cleaned.shape[0], yi + 2)
        x1 = min(cleaned.shape[1], xi + 2)
        patch = cleaned[y0:y1, x0:x1]
        if patch.size == 0:
            return 255.0
        return float(patch.mean())
