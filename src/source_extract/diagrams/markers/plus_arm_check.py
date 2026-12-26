"""source_extract.diagrams.markers.plus_arm_check — Keep a plus only when both arms are present."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class PlusArmCheck:
    """Accept a plus with two short arms, including a plus sitting on one grid line."""

    def accepts(self, gray: np.ndarray, x_page: float, y_page: float) -> bool:
        horizontal, vertical = self.arm_runs(gray, x_page, y_page)
        shorter = min(horizontal, vertical)
        longer = max(horizontal, vertical)
        arm_min = int(MARKER_READ_LIMITS["plus_arm_min_px"])
        on_grid_min = int(MARKER_READ_LIMITS["plus_on_grid_arm_min_px"])
        arm_max = int(MARKER_READ_LIMITS["plus_arm_max_px"])
        grid_run = int(MARKER_READ_LIMITS["grid_run_px"])
        if shorter < arm_min:
            return False
        if horizontal >= grid_run and vertical >= grid_run:
            return False
        gapped_h, gapped_v = self.gapped_spans(gray, x_page, y_page)
        if gapped_h > arm_max and gapped_v > arm_max:
            return False
        if shorter < on_grid_min and longer > arm_max:
            return False
        return True

    def gapped_spans(
        self,
        gray: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[int, int]:
        gap = int(MARKER_READ_LIMITS["plus_grid_gap_px"])
        limit = int(MARKER_READ_LIMITS["plus_span_limit_px"])
        horizontal = self._gapped_span(gray, x_page, y_page, True, gap, limit)
        vertical = self._gapped_span(gray, x_page, y_page, False, gap, limit)
        return horizontal, vertical

    def arm_runs(
        self,
        gray: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> tuple[int, int]:
        xi = int(round(x_page))
        yi = int(round(y_page))
        horizontal = max(self._horizontal_run(gray, xi, yi + dy) for dy in (-1, 0, 1))
        vertical = max(self._vertical_run(gray, xi + dx, yi) for dx in (-1, 0, 1))
        return horizontal, vertical

    def _horizontal_run(self, gray: np.ndarray, x_page: int, y_page: int) -> int:
        if not self._on_page(gray, x_page, y_page):
            return 0
        seed = self._ink_seed(gray, x_page, y_page, horizontal=True)
        if seed is None:
            return 0
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        left = seed
        while left > 0 and gray[y_page, left - 1] < threshold:
            left -= 1
        right = seed
        while right + 1 < gray.shape[1] and gray[y_page, right + 1] < threshold:
            right += 1
        return right - left + 1

    def _vertical_run(self, gray: np.ndarray, x_page: int, y_page: int) -> int:
        if not self._on_page(gray, x_page, y_page):
            return 0
        seed = self._ink_seed(gray, x_page, y_page, horizontal=False)
        if seed is None:
            return 0
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        top = seed
        while top > 0 and gray[top - 1, x_page] < threshold:
            top -= 1
        bottom = seed
        while bottom + 1 < gray.shape[0] and gray[bottom + 1, x_page] < threshold:
            bottom += 1
        return bottom - top + 1

    def _ink_seed(
        self,
        gray: np.ndarray,
        x_page: int,
        y_page: int,
        horizontal: bool,
    ) -> int | None:
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        if horizontal:
            if gray[y_page, x_page] < threshold:
                return x_page
            for delta in range(-2, 3):
                xx = x_page + delta
                if 0 <= xx < gray.shape[1] and gray[y_page, xx] < threshold:
                    return xx
            return None
        if gray[y_page, x_page] < threshold:
            return y_page
        for delta in range(-2, 3):
            yy = y_page + delta
            if 0 <= yy < gray.shape[0] and gray[yy, x_page] < threshold:
                return yy
        return None

    def _gapped_span(
        self,
        gray: np.ndarray,
        x_page: float,
        y_page: float,
        horizontal: bool,
        gap: int,
        limit: int,
    ) -> int:
        xi = int(round(x_page))
        yi = int(round(y_page))
        negative = self._gapped_reach(gray, xi, yi, horizontal, -1, gap, limit)
        positive = self._gapped_reach(gray, xi, yi, horizontal, 1, gap, limit)
        return negative + positive + 1

    def _gapped_reach(
        self,
        gray: np.ndarray,
        xi: int,
        yi: int,
        horizontal: bool,
        step: int,
        gap: int,
        limit: int,
    ) -> int:
        reach = 0
        miss = 0
        for distance in range(1, limit + 1):
            xx = xi + (distance * step if horizontal else 0)
            yy = yi + (0 if horizontal else distance * step)
            if self._band_ink(gray, xx, yy, horizontal):
                reach = distance
                miss = 0
            else:
                miss += 1
                if miss > gap:
                    break
        return reach

    def _band_ink(
        self,
        gray: np.ndarray,
        x_page: int,
        y_page: int,
        horizontal: bool,
    ) -> bool:
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        for offset in (-1, 0, 1):
            xx = x_page if horizontal else x_page + offset
            yy = y_page + offset if horizontal else y_page
            if self._on_page(gray, xx, yy) and gray[yy, xx] < threshold:
                return True
        return False

    def _on_page(self, gray: np.ndarray, x_page: int, y_page: int) -> bool:
        return 0 <= x_page < gray.shape[1] and 0 <= y_page < gray.shape[0]
