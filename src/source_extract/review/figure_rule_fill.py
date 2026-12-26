"""Fill plot grid lines and axis rules with named isolation colours."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.constants.figure_review_limits import FIGURE_FILL_COLORS, FIGURE_REVIEW_LIMITS
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class FigureRuleFill:
    """Paint long horizontal and vertical rules, then the plot frame."""

    def apply(
        self,
        rgb: np.ndarray,
        gray: np.ndarray,
        filled: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> None:
        x0, y0, x1, y1 = plot_box
        grid_thr = int(MARKER_READ_LIMITS["grid_ink_threshold"])
        run = int(MARKER_READ_LIMITS["grid_run_px"])
        ink = (gray < grid_thr).astype(np.uint8)
        horiz = cv2.morphologyEx(
            ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (run, 1))
        )
        vert = cv2.morphologyEx(
            ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, run))
        )
        plot = np.zeros(gray.shape, dtype=bool)
        plot[y0:y1, x0:x1] = True
        grid = ((horiz | vert) > 0) & plot & (filled == 0)
        rgb[grid] = FIGURE_FILL_COLORS["grid"]
        filled[grid] = 1
        band = int(FIGURE_REVIEW_LIMITS["axis_band_px"])
        axis = np.zeros(gray.shape, dtype=bool)
        axis[max(0, y0 - band) : min(gray.shape[0], y0 + band + 1), x0:x1] = True
        axis[max(0, y1 - band) : min(gray.shape[0], y1 + band + 1), x0:x1] = True
        axis[y0:y1, max(0, x0 - band) : min(gray.shape[1], x0 + band + 1)] = True
        axis[y0:y1, max(0, x1 - band) : min(gray.shape[1], x1 + band + 1)] = True
        axis_ink = axis & (gray < grid_thr) & (filled == 0)
        rgb[axis_ink] = FIGURE_FILL_COLORS["axis"]
        filled[axis_ink] = 1
