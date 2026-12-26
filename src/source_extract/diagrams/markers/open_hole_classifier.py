"""source_extract.diagrams.markers.open_hole_classifier — Read a closed paper hole."""

from __future__ import annotations

from collections import deque

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class OpenHoleClassifier:
    """Measure the closed paper hole around an open-marker centre."""

    def centre(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[float, float] | None:
        packed = self._hole(cleaned, int(round(x_page)), int(round(y_page)))
        if packed is None:
            return None
        cells = packed[1]
        cx = float(np.mean([cell[1] for cell in cells]))
        cy = float(np.mean([cell[0] for cell in cells]))
        if self._hole(cleaned, int(round(cx)), int(round(cy))) is None:
            return float(x_page), float(y_page)
        return cx, cy

    def circularity(self, cleaned: np.ndarray, x_page: float, y_page: float) -> float | None:
        packed = self._hole(cleaned, int(round(x_page)), int(round(y_page)))
        if packed is None:
            return None
        contours, _ = cv2.findContours(packed[0], cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            return None
        contour = max(contours, key=cv2.contourArea)
        area = float(cv2.contourArea(contour))
        peri = float(cv2.arcLength(contour, True))
        if peri <= 0.0:
            return None
        return float(4.0 * np.pi * area / (peri * peri))

    def recentre_cover(
        self,
        cleaned: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[float, float]:
        xi = int(round(x_page))
        yi = int(round(y_page))
        if self.ring_cover(cleaned, xi, yi) >= int(MARKER_READ_LIMITS["open_ring_cover_min"]):
            return x_page, y_page
        reach = int(MARKER_READ_LIMITS["open_ring_search_px"])
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        best: tuple[int, int, int, int] | None = None
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                xx = xi + dx
                yy = yi + dy
                if not (1 <= yy < cleaned.shape[0] - 1 and 1 <= xx < cleaned.shape[1] - 1):
                    continue
                if int(cleaned[yy, xx]) < ink:
                    continue
                if float(cleaned[yy - 1 : yy + 2, xx - 1 : xx + 2].mean()) < float(
                    MARKER_READ_LIMITS["open_circle_centre_min"]
                ):
                    continue
                cover = self.ring_cover(cleaned, xx, yy)
                if cover < int(MARKER_READ_LIMITS["open_ring_cover_min"]):
                    continue
                dist = dx * dx + dy * dy
                item = (cover, -dist, xx, yy)
                if best is None or item > best:
                    best = item
        if best is None:
            return x_page, y_page
        return float(best[2]), float(best[3])

    def ring_cover(self, cleaned: np.ndarray, x_page: int, y_page: int) -> int:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        best = 0
        for radius in range(3, 8):
            hits = 0
            for angle in range(0, 360, 10):
                rad = np.deg2rad(angle)
                ok = False
                for delta in (-1, 0, 1):
                    xx = int(round(x_page + (radius + delta) * np.cos(rad)))
                    yy = int(round(y_page + (radius + delta) * np.sin(rad)))
                    if (
                        0 <= yy < cleaned.shape[0]
                        and 0 <= xx < cleaned.shape[1]
                        and int(cleaned[yy, xx]) < ink
                    ):
                        ok = True
                        break
                hits += int(ok)
            best = max(best, hits)
        return best

    def looks_round(self, cleaned: np.ndarray, x_page: float, y_page: float) -> bool:
        value = self.circularity(cleaned, x_page, y_page)
        if value is None:
            return False
        return value >= float(MARKER_READ_LIMITS["open_hole_circle_circ"])

    def _hole(
        self,
        cleaned: np.ndarray,
        x_page: int,
        y_page: int,
    ) -> tuple[np.ndarray, list[tuple[int, int]]] | None:
        ink = int(MARKER_READ_LIMITS["ink_threshold"])
        reach = int(MARKER_READ_LIMITS["open_hole_reach_px"])
        if not (0 <= y_page < cleaned.shape[0] and 0 <= x_page < cleaned.shape[1]):
            return None
        if int(cleaned[y_page, x_page]) < ink:
            return None
        paper = cleaned >= ink
        seen = np.zeros(cleaned.shape, dtype=np.uint8)
        queue: deque[tuple[int, int]] = deque([(y_page, x_page)])
        seen[y_page, x_page] = 1
        cells: list[tuple[int, int]] = []
        while queue:
            cy, cx = queue.popleft()
            cells.append((cy, cx))
            if abs(cy - y_page) >= reach or abs(cx - x_page) >= reach:
                return None
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny = cy + dy
                nx = cx + dx
                if not (0 <= ny < cleaned.shape[0] and 0 <= nx < cleaned.shape[1]):
                    return None
                if seen[ny, nx] or not paper[ny, nx]:
                    continue
                seen[ny, nx] = 1
                queue.append((ny, nx))
        low = int(MARKER_READ_LIMITS["open_hole_min_area"])
        high = int(MARKER_READ_LIMITS["open_hole_max_area"])
        if not (low <= len(cells) <= high):
            return None
        return seen, cells
