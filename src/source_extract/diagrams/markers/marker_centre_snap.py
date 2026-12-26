"""source_extract.diagrams.markers.marker_centre_snap — Move a peak onto the marker centre."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.cross_shape_check import CrossShapeCheck
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder
from source_extract.diagrams.markers.open_hole_classifier import OpenHoleClassifier
from source_extract.diagrams.markers.triangle_shape_check import TriangleShapeCheck


class MarkerCentreSnap:
    """Search a small window for the centre that best fits the marker shape."""

    def __init__(self) -> None:
        self._circles = OpenCircleFinder()
        self._cross = CrossShapeCheck()
        self._triangles = TriangleShapeCheck()
        self._holes = OpenHoleClassifier()

    def snap(
        self,
        cleaned: np.ndarray,
        shape: MarkerShape,
        x_page: float,
        y_page: float,
        radius: int,
        template: np.ndarray | None = None,
    ) -> tuple[float, float]:
        if shape is MarkerShape.OPEN_CIRCLE:
            return self._snap_open(cleaned, x_page, y_page, radius)
        if shape is MarkerShape.FILLED_CIRCLE:
            return self._snap_filled(cleaned, x_page, y_page)
        if (
            shape is MarkerShape.OTHER
            and template is not None
            and self._cross.looks_like_x(template)
        ):
            return self._snap_cross(cleaned, x_page, y_page)
        if shape in (
            MarkerShape.OPEN_TRIANGLE,
            MarkerShape.FILLED_TRIANGLE,
            MarkerShape.OPEN_INVERTED_TRIANGLE,
            MarkerShape.FILLED_INVERTED_TRIANGLE,
        ):
            return self._snap_triangle(cleaned, shape, x_page, y_page, radius)
        return x_page, y_page

    def _snap_triangle(
        self,
        cleaned: np.ndarray,
        shape: MarkerShape,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> tuple[float, float]:
        filled = shape in (MarkerShape.FILLED_TRIANGLE, MarkerShape.FILLED_INVERTED_TRIANGLE)
        inverted = shape in (
            MarkerShape.OPEN_INVERTED_TRIANGLE,
            MarkerShape.FILLED_INVERTED_TRIANGLE,
        )
        reach = int(MARKER_READ_LIMITS["snap_radius_px"])
        best: tuple[int, float, float] | None = None
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                cx = x_page + dx
                cy = y_page + dy
                if not self._triangles.accepts(cleaned, cx, cy, radius, filled, inverted):
                    continue
                if not filled and self._holes.looks_round(cleaned, cx, cy):
                    continue
                score = -(dx * dx + dy * dy)
                if best is None or score > best[0]:
                    best = (score, cx, cy)
        if best is None:
            return x_page, y_page
        return best[1], best[2]

    def _snap_open(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> tuple[float, float]:
        reach = int(MARKER_READ_LIMITS["snap_radius_px"])
        best: tuple[float, float, float] | None = None
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                cx = x_page + dx
                cy = y_page + dy
                xi = int(round(cx))
                yi = int(round(cy))
                if not (0 <= yi < cleaned.shape[0] and 0 <= xi < cleaned.shape[1]):
                    continue
                hits = self._circles.ring_hits(cleaned, xi, yi, radius)
                centre = float(cleaned[yi, xi])
                score = float(hits) + centre / 255.0 - 0.05 * (dx * dx + dy * dy)
                if best is None or score > best[0]:
                    best = (score, cx, cy)
        if best is None:
            return x_page, y_page
        return best[1], best[2]

    def _snap_cross(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[float, float]:
        reach = int(MARKER_READ_LIMITS["snap_radius_px"])
        best: tuple[int, float, float] | None = None
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                cx = x_page + dx
                cy = y_page + dy
                if not self._cross.exact_x(cleaned, cx, cy):
                    continue
                score = -(dx * dx + dy * dy)
                if best is None or score > best[0]:
                    best = (score, cx, cy)
        if best is None:
            return x_page, y_page
        return best[1], best[2]

    def _snap_filled(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[float, float]:
        reach = int(MARKER_READ_LIMITS["snap_radius_px"])
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        y0 = max(0, yi - reach)
        x0 = max(0, xi - reach)
        y1 = min(cleaned.shape[0], yi + reach + 1)
        x1 = min(cleaned.shape[1], xi + reach + 1)
        patch = cleaned[y0:y1, x0:x1]
        ys, xs = np.nonzero(patch < ink)
        if ys.size < 4:
            return x_page, y_page
        return float(x0 + xs.mean()), float(y0 + ys.mean())
