"""source_extract.diagrams.markers.square_shape_check — Keep a centre that sits in a square marker."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder


class SquareShapeCheck:
    """Accept an open square with a clear centre and a filled square with ink."""

    def __init__(self) -> None:
        self._circles = OpenCircleFinder()

    def accepts_open(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        if self._centre_mean(cleaned, x_page, y_page) < float(
            MARKER_READ_LIMITS["open_circle_centre_min"]
        ):
            return False
        if not self._circles.compact(cleaned, x_page, y_page, radius):
            return False
        need = int(MARKER_READ_LIMITS["shape_side_hits"])
        low = int(MARKER_READ_LIMITS["open_circle_min_radius_px"])
        high = int(MARKER_READ_LIMITS["open_circle_max_radius_px"])
        for trial in range(low, high + 1):
            if self._side_hits(cleaned, x_page, y_page, trial) >= need:
                return True
        return self._side_hits(cleaned, x_page, y_page, radius) >= need

    def accepts_filled(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        if self._centre_mean(cleaned, x_page, y_page) > float(
            MARKER_READ_LIMITS["filled_centre_max"]
        ):
            return False
        return self._circles.compact(cleaned, x_page, y_page, radius)

    def _side_hits(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> int:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        hits = 0
        for dx, dy in ((radius, 0), (-radius, 0), (0, radius), (0, -radius)):
            if self._near_ink(cleaned, xi + dx, yi + dy, ink):
                hits += 1
        return hits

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
