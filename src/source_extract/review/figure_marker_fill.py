"""Fill each detected marker with its series colour on a working crop."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.constants.figure_review_limits import (
    FIGURE_REVIEW_LIMITS,
    FIGURE_SERIES_FILL_COLORS,
)


class FigureMarkerFill:
    """Paint every kept mark so the printed marker ink leaves the crop."""

    def apply(
        self,
        rgb: np.ndarray,
        filled: np.ndarray,
        marks: list[dict],
        series_ids: list[str],
    ) -> None:
        radius = int(FIGURE_REVIEW_LIMITS["marker_fill_radius_px"])
        for mark in marks:
            series = str(mark.get("series") or "")
            index = series_ids.index(series) if series in series_ids else 0
            color = FIGURE_SERIES_FILL_COLORS[index % len(FIGURE_SERIES_FILL_COLORS)]
            x = int(round(float(mark["xPage"])))
            y = int(round(float(mark["yPage"])))
            cv2.circle(rgb, (x, y), radius, color, thickness=-1)
            cv2.circle(filled, (x, y), radius, 1, thickness=-1)
