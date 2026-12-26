"""source_extract.diagrams.markers.grid_suppressor — Clear plot grid ink and keep marker ink."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class GridSuppressor:
    """Return a copy of the page with plot grid ink cleared."""

    def suppress(
        self,
        gray: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> np.ndarray:
        lined = self._clear_lines(gray, plot_box)
        row_bands, col_bands = self._grid_bands(lined, plot_box)
        if row_bands or col_bands:
            return self._clear_bands(lined, plot_box, row_bands, col_bands)
        return lined

    def _clear_lines(
        self,
        gray: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> np.ndarray:
        x0, y0, x1, y1 = plot_box
        grid_thr = int(MARKER_READ_LIMITS["grid_ink_threshold"])
        marker_thr = int(MARKER_READ_LIMITS["ink_threshold"])
        run = int(MARKER_READ_LIMITS["grid_run_px"])
        line_ink = (gray < grid_thr).astype(np.uint8)
        horiz = cv2.morphologyEx(
            line_ink,
            cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_RECT, (run, 1)),
        )
        vert = cv2.morphologyEx(
            line_ink,
            cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_RECT, (1, run)),
        )
        pad = int(MARKER_READ_LIMITS["grid_band_pad_px"])
        grid = cv2.dilate(horiz | vert, np.ones((3, 3), np.uint8), iterations=pad).astype(bool)
        seed = (gray < marker_thr) & ~grid
        reach = int(MARKER_READ_LIMITS["grid_restore_px"])
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        near = cv2.dilate(seed.astype(np.uint8), kernel, iterations=reach).astype(bool)
        clear = grid & (gray < grid_thr) & ~near
        work = gray.copy()
        plot = np.zeros(gray.shape, dtype=bool)
        plot[y0:y1, x0:x1] = True
        work[clear & plot] = 255
        return work

    def _grid_bands(
        self,
        gray: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
        x0, y0, x1, y1 = plot_box
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        cut = float(MARKER_READ_LIMITS["grid_band_fraction"])
        ink = gray[y0:y1, x0:x1] < threshold
        rows = self._bands(ink.mean(axis=1), cut, y0)
        cols = self._bands(ink.mean(axis=0), cut, x0)
        return rows, cols

    def _bands(
        self,
        fraction: np.ndarray,
        cut: float,
        origin: int,
    ) -> list[tuple[int, int]]:
        gap = int(MARKER_READ_LIMITS["grid_band_gap_px"])
        found: list[tuple[int, int]] = []
        start: int | None = None
        last = -gap - 1
        for index, value in enumerate(fraction):
            if value <= cut:
                continue
            if start is None or index - last > gap:
                if start is not None:
                    found.append((origin + start, origin + last))
                start = index
            last = index
        if start is not None:
            found.append((origin + start, origin + last))
        return found

    def _clear_bands(
        self,
        gray: np.ndarray,
        plot_box: tuple[int, int, int, int],
        row_bands: list[tuple[int, int]],
        col_bands: list[tuple[int, int]],
    ) -> np.ndarray:
        work = gray.copy()
        x0, y0, x1, y1 = plot_box
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        ink = gray < threshold
        grid = np.zeros(gray.shape, dtype=bool)
        pad = int(MARKER_READ_LIMITS["grid_band_pad_px"])
        for start, end in row_bands:
            grid[max(y0, start - pad) : min(y1, end + pad + 1), x0:x1] = True
        for start, end in col_bands:
            grid[y0:y1, max(x0, start - pad) : min(x1, end + pad + 1)] = True
        seed = ink & ~grid
        reach = int(MARKER_READ_LIMITS["grid_restore_px"])
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        dilated = cv2.dilate(seed.astype(np.uint8), kernel, iterations=reach).astype(bool)
        restore = ink & grid & dilated
        clear = grid & ink & ~restore
        plot = np.zeros(gray.shape, dtype=bool)
        plot[y0:y1, x0:x1] = True
        work[clear & plot] = 255
        return work

    def _clear_runs(
        self,
        gray: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> np.ndarray:
        work = gray.copy()
        x0, y0, x1, y1 = plot_box
        threshold = int(MARKER_READ_LIMITS["ink_threshold"])
        run = int(MARKER_READ_LIMITS["grid_run_px"])
        ink = work < threshold
        for y in range(y0, y1):
            x = x0
            while x < x1:
                if not ink[y, x]:
                    x += 1
                    continue
                start = x
                while x < x1 and ink[y, x]:
                    x += 1
                if x - start >= run:
                    work[y, start:x] = 255
        ink = work < threshold
        for x in range(x0, x1):
            y = y0
            while y < y1:
                if not ink[y, x]:
                    y += 1
                    continue
                start = y
                while y < y1 and ink[y, x]:
                    y += 1
                if y - start >= run:
                    work[start:y, x] = 255
        return work
