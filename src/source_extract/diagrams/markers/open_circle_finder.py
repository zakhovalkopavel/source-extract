"""source_extract.diagrams.markers.open_circle_finder — Find open-circle centres by ring ink."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class OpenCircleFinder:
    """Propose open-circle centres whose ring is ink and whose centre is clear."""

    def find(
        self,
        cleaned: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> list[tuple[float, float, int]]:
        x0, y0, x1, y1 = plot_box
        crop = cleaned[y0:y1, x0:x1]
        if crop.size == 0:
            return []
        blur = cv2.GaussianBlur(crop, (5, 5), 0)
        circles = cv2.HoughCircles(
            blur,
            cv2.HOUGH_GRADIENT,
            dp=float(MARKER_READ_LIMITS["open_circle_hough_dp"]),
            minDist=float(MARKER_READ_LIMITS["open_circle_min_dist_px"]),
            param1=float(MARKER_READ_LIMITS["open_circle_hough_param1"]),
            param2=float(MARKER_READ_LIMITS["open_circle_hough_param2"]),
            minRadius=int(MARKER_READ_LIMITS["open_circle_min_radius_px"]),
            maxRadius=int(MARKER_READ_LIMITS["open_circle_max_radius_px"]),
        )
        if circles is None:
            return []
        found: list[tuple[float, float, int]] = []
        for cx, cy, radius in circles[0]:
            x_page = float(x0 + cx)
            y_page = float(y0 + cy)
            rad = max(3, int(round(float(radius))))
            if self.ring_ok(cleaned, x_page, y_page, rad) and self.compact(
                cleaned, x_page, y_page, rad
            ):
                found.append((x_page, y_page, rad))
        return found

    def round_any(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        low = int(MARKER_READ_LIMITS["open_circle_min_radius_px"])
        high = int(MARKER_READ_LIMITS["open_circle_max_radius_px"])
        return any(self.round_ring(cleaned, x_page, y_page, trial) for trial in range(low, high + 1))

    def radial_ok(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        median, inliers = self._radial_stats(cleaned, x_page, y_page)
        return median >= float(MARKER_READ_LIMITS["open_circle_radial_median_min"]) and inliers >= int(
            MARKER_READ_LIMITS["open_circle_radial_inliers"]
        )

    def _radial_stats(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[float, int]:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        step = int(MARKER_READ_LIMITS["open_circle_ring_step_deg"])
        limit = int(MARKER_READ_LIMITS["open_circle_max_radius_px"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        radii: list[int] = []
        for angle in range(0, 360, step):
            rad = np.deg2rad(angle)
            hit = limit + 1
            for dist in range(2, limit + 1):
                xx = int(round(xi + dist * np.cos(rad)))
                yy = int(round(yi + dist * np.sin(rad)))
                if (
                    0 <= yy < cleaned.shape[0]
                    and 0 <= xx < cleaned.shape[1]
                    and int(cleaned[yy, xx]) < ink
                ):
                    hit = dist
                    break
            radii.append(hit)
        values = np.array(radii)
        median = float(np.median(values))
        inliers = int(np.sum(np.abs(values - median) <= 1))
        return median, inliers

    def round_ring(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        if not self.ring_ok(cleaned, x_page, y_page, radius):
            return False
        hits = self.ring_hits(
            cleaned, int(round(x_page)), int(round(y_page)), radius
        )
        if hits < int(MARKER_READ_LIMITS["open_circle_round_hits"]):
            return False
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        widths = [
            self._row_width(cleaned, x_page, y_page + dy, radius, ink)
            for dy in (-radius, 0, radius)
        ]
        need = max(radius, 2 * radius - 2)
        if min(widths) < need or max(widths) - min(widths) > 4:
            return False
        return abs(widths[0] - widths[2]) <= 4

    def _row_width(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
        ink: int,
    ) -> int:
        xi = int(round(x_page))
        yi = int(round(y_page))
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

    def ring_ok(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int,
    ) -> bool:
        xi = int(round(x_page))
        yi = int(round(y_page))
        if not (2 <= xi < cleaned.shape[1] - 2 and 2 <= yi < cleaned.shape[0] - 2):
            return False
        centre_min = float(MARKER_READ_LIMITS["open_circle_centre_min"])
        if float(cleaned[yi, xi]) < centre_min:
            return False
        hits = self.ring_hits(cleaned, xi, yi, radius)
        return hits >= int(MARKER_READ_LIMITS["open_circle_ring_hits"])

    def compact(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
        radius: int | None = None,
    ) -> bool:
        pad = int(MARKER_READ_LIMITS["marker_compact_pad_px"])
        reach = (
            int(radius)
            if radius is not None
            else int(MARKER_READ_LIMITS["open_circle_default_radius_px"])
        ) + pad
        limit = int(MARKER_READ_LIMITS["marker_compact_max_px"])
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        xi = int(round(x_page))
        yi = int(round(y_page))
        y0 = max(0, yi - reach)
        x0 = max(0, xi - reach)
        y1 = min(cleaned.shape[0], yi + reach + 1)
        x1 = min(cleaned.shape[1], xi + reach + 1)
        patch = cleaned[y0:y1, x0:x1] < ink
        yy, xx = np.ogrid[y0:y1, x0:x1]
        local = patch & ((xx - xi) ** 2 + (yy - yi) ** 2 <= reach * reach)
        if not local.any():
            return False
        ys, xs = np.nonzero(local)
        width = int(xs.max() - xs.min() + 1)
        height = int(ys.max() - ys.min() + 1)
        if width > limit or height > limit:
            return False
        return max(width, height) <= 2.2 * max(1, min(width, height))

    def ring_hits(
        self,
        cleaned: np.ndarray,
        x_page: int,
        y_page: int,
        radius: int,
    ) -> int:
        step = int(MARKER_READ_LIMITS["open_circle_ring_step_deg"])
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        hits = 0
        for angle in range(0, 360, step):
            rad = np.deg2rad(angle)
            ok = False
            for delta in (-1, 0, 1):
                sx = int(round(x_page + (radius + delta) * np.cos(rad)))
                sy = int(round(y_page + (radius + delta) * np.sin(rad)))
                if (
                    0 <= sy < cleaned.shape[0]
                    and 0 <= sx < cleaned.shape[1]
                    and int(cleaned[sy, sx]) < ink
                ):
                    ok = True
                    break
            hits += int(ok)
        return hits
