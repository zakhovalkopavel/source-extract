"""source_extract.diagrams.markers.grid_suppressor — Clear long axis-aligned grid runs inside the plot."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class GridSuppressor:
    """Return a copy of the page with long plot grid runs cleared."""

    def suppress(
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
