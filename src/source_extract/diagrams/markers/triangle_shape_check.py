"""source_extract.diagrams.markers.triangle_shape_check — Keep a centre that sits in a triangle."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder


class TriangleShapeCheck:
    """Accept an open or filled triangle from centre ink and a compact outline."""

    def __init__(self) -> None:
        self._circles = OpenCircleFinder()

    def accepts(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
        filled: bool,
        inverted: bool,
    ) -> bool:
        centre = self._centre_mean(cleaned, x_page, y_page)
        if filled:
            if centre > float(MARKER_READ_LIMITS["filled_centre_max"]):
                return False
        elif centre < float(MARKER_READ_LIMITS["filled_centre_max"]):
            return False
        if not self._circles.compact(cleaned, x_page, y_page, radius):
            return False
        low = int(MARKER_READ_LIMITS["open_circle_min_radius_px"])
        high = int(MARKER_READ_LIMITS["open_circle_max_radius_px"])
        for trial in range(low, high + 1):
            if self._base_and_apex(cleaned, x_page, y_page, trial, inverted):
                return True
        return self._base_and_apex(cleaned, x_page, y_page, radius, inverted)

    def _base_and_apex(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
        inverted: bool,
    ) -> bool:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        apex_dy = radius if inverted else -radius
        base_dy = -radius if inverted else radius
        apex = self._near_ink(cleaned, xi, yi + apex_dy, ink)
        left = self._near_ink(cleaned, xi - radius, yi + base_dy, ink)
        right = self._near_ink(cleaned, xi + radius, yi + base_dy, ink)
        base = self._near_ink(cleaned, xi, yi + base_dy, ink)
        if not (apex and base and left and right):
            return False
        top = self._row_width(cleaned, xi, yi - radius, radius, ink)
        bottom = self._row_width(cleaned, xi, yi + radius, radius, ink)
        if inverted:
            return top >= bottom + 3
        return bottom >= top + 3

    def _row_width(
        self,
        cleaned: np.ndarray,
        xi: int,
        yi: int,
        radius: int,
        ink: int,
    ) -> int:
        best = 0
        for row in (yi - 1, yi, yi + 1):
            xs = [
                x
                for x in range(xi - radius - 1, xi + radius + 2)
                if 0 <= row < cleaned.shape[0]
                and 0 <= x < cleaned.shape[1]
                and int(cleaned[row, x]) < ink
            ]
            if xs:
                best = max(best, xs[-1] - xs[0] + 1)
        return best

    def _near_ink(self, cleaned: np.ndarray, x_page: int, y_page: int, ink: int) -> bool:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yy = y_page + dy
                xx = x_page + dx
                if (
                    0 <= yy < cleaned.shape[0]
                    and 0 <= xx < cleaned.shape[1]
                    and int(cleaned[yy, xx]) < ink
                ):
                    return True
        return False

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
