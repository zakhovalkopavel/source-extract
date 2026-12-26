"""source_extract.diagrams.markers.cross_shape_check — Keep an x mark or another compact marker."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder


class CrossShapeCheck:
    """Accept a short x, or another compact legend mark such as a star or diamond."""

    def __init__(self) -> None:
        self._circles = OpenCircleFinder()

    def accepts(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
        template: np.ndarray | None = None,
    ) -> bool:
        if template is not None and self.looks_like_x(template):
            return self._exact_x(cleaned, x_page, y_page) and self._open_axes(
                cleaned, x_page, y_page, radius
            )
        if self._both_diagonals(cleaned, x_page, y_page):
            return True
        if self._one_diagonal(cleaned, x_page, y_page):
            return False
        if self._thin_stroke(cleaned, x_page, y_page, radius):
            return False
        if not self._circles.compact(cleaned, x_page, y_page, radius):
            return False
        fraction = self._ink_fraction(cleaned, x_page, y_page, radius)
        return float(MARKER_READ_LIMITS["other_ink_min"]) <= fraction <= float(
            MARKER_READ_LIMITS["other_ink_max"]
        )

    def looks_like_x(self, template: np.ndarray) -> bool:
        cx = template.shape[1] / 2.0
        cy = template.shape[0] / 2.0
        centre_axis = max(
            self._exact_axis(template, cx, cy, 1, 0),
            self._exact_axis(template, cx, cy, 0, 1),
        )
        if centre_axis > int(MARKER_READ_LIMITS["x_centre_axis_max_px"]):
            return False
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if self._x_runs(template, cx + dx, cy + dy):
                    return True
        return False

    def _x_runs(self, template: np.ndarray, cx: float, cy: float) -> bool:
        first = self._exact_diagonal(template, cx, cy, 1)
        second = self._exact_diagonal(template, cx, cy, -1)
        axis = max(
            self._exact_axis(template, cx, cy, 1, 0),
            self._exact_axis(template, cx, cy, 0, 1),
        )
        run_min = int(MARKER_READ_LIMITS["shape_run_min_px"])
        return min(first, second) >= run_min and axis <= min(first, second) + 1

    def _open_axes(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        reach = max(3, radius - 2)
        xi = int(round(x_page))
        yi = int(round(y_page))
        dark = 0
        for dx, dy in ((reach, 0), (-reach, 0), (0, reach), (0, -reach)):
            if self._pixel_ink(cleaned, xi + dx, yi + dy, ink):
                dark += 1
        return dark <= 1

    def exact_x(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        first = self._exact_diagonal(cleaned, x_page, y_page, 1)
        second = self._exact_diagonal(cleaned, x_page, y_page, -1)
        run_min = int(MARKER_READ_LIMITS["shape_run_min_px"])
        run_max = int(MARKER_READ_LIMITS["shape_run_max_px"])
        return min(first, second) >= run_min and max(first, second) <= run_max

    def _exact_x(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        return self.exact_x(cleaned, x_page, y_page)

    def _both_diagonals(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        first = self._diagonal_run(cleaned, x_page, y_page, 1)
        second = self._diagonal_run(cleaned, x_page, y_page, -1)
        run_min = int(MARKER_READ_LIMITS["shape_run_min_px"])
        run_max = int(MARKER_READ_LIMITS["shape_run_max_px"])
        shorter = min(first, second)
        longer = max(first, second)
        return shorter >= run_min and longer <= run_max

    def _one_diagonal(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        first = self._diagonal_run(cleaned, x_page, y_page, 1)
        second = self._diagonal_run(cleaned, x_page, y_page, -1)
        run_min = int(MARKER_READ_LIMITS["shape_run_min_px"])
        return max(first, second) >= run_min and min(first, second) < run_min

    def _exact_diagonal(
        self,
        image: np.ndarray,
        x_page: float,
        y_page: float,
        slope: int,
    ) -> int:
        return self._exact_axis(image, x_page, y_page, 1, slope)

    def _exact_axis(
        self,
        image: np.ndarray,
        x_page: float,
        y_page: float,
        dx: int,
        dy: int,
    ) -> int:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        run_max = int(MARKER_READ_LIMITS["shape_run_max_px"])
        run = 1 if self._pixel_ink(image, xi, yi, ink) else 0
        for step in (-1, 1):
            reach = 0
            miss = 0
            for distance in range(1, run_max + 1):
                xx = xi + distance * step * dx
                yy = yi + distance * step * dy
                if self._pixel_ink(image, xx, yy, ink):
                    reach = distance
                    miss = 0
                else:
                    miss += 1
                    if miss > 1:
                        break
            run += reach
        return run

    def _pixel_ink(self, image: np.ndarray, x_page: int, y_page: int, ink: int) -> bool:
        return (
            0 <= y_page < image.shape[0]
            and 0 <= x_page < image.shape[1]
            and int(image[y_page, x_page]) < ink
        )

    def _diagonal_run(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        slope: int,
    ) -> int:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        run_max = int(MARKER_READ_LIMITS["shape_run_max_px"])
        return 1 + self._reach(cleaned, xi, yi, slope, -1, ink, run_max) + self._reach(
            cleaned, xi, yi, slope, 1, ink, run_max
        )

    def _reach(
        self,
        cleaned: np.ndarray,
        xi: int,
        yi: int,
        slope: int,
        step: int,
        ink: int,
        run_max: int,
    ) -> int:
        reach = 0
        miss = 0
        for distance in range(1, run_max + 1):
            xx = xi + distance * step
            yy = yi + distance * step * slope
            if self._near_ink(cleaned, xx, yy, ink):
                reach = distance
                miss = 0
            else:
                miss += 1
                if miss > 1:
                    break
        return reach

    def _thin_stroke(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        half = int(MARKER_READ_LIMITS["marker_compact_half_px"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        y0 = max(0, yi - half)
        x0 = max(0, xi - half)
        y1 = min(cleaned.shape[0], yi + half + 1)
        x1 = min(cleaned.shape[1], xi + half + 1)
        patch = cleaned[y0:y1, x0:x1] < ink
        if not patch.any():
            return False
        ys, xs = np.nonzero(patch)
        width = int(xs.max() - xs.min() + 1)
        height = int(ys.max() - ys.min() + 1)
        span = max(width, height)
        thick = min(width, height)
        return span > radius * 2 + 2 and thick <= max(3, radius // 2)

    def _ink_fraction(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> float:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        y0 = max(0, yi - radius)
        x0 = max(0, xi - radius)
        y1 = min(cleaned.shape[0], yi + radius + 1)
        x1 = min(cleaned.shape[1], xi + radius + 1)
        patch = cleaned[y0:y1, x0:x1]
        if patch.size == 0:
            return 0.0
        return float((patch < ink).mean())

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
