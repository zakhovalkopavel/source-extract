"""source_extract.diagrams.markers.legend_template — Crop one legend marker as a match template."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.series_config import SeriesConfig


class LegendTemplate:
    """Grey template and ink fraction of one legend marker."""

    def __init__(self, series: SeriesConfig, gray: np.ndarray) -> None:
        x0, y0, x1, y1 = series.legend_box
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"empty legend box for series {series.series_id}")
        self.series = series
        self.image = gray[y0:y1, x0:x1].astype(np.float32)
        if self.image.size == 0:
            raise ValueError(f"legend box outside the page for series {series.series_id}")
        threshold = float(MARKER_READ_LIMITS["ink_threshold"])
        self.ink_fraction = float((self.image < threshold).mean())
        self.half_w = self.image.shape[1] / 2.0
        self.half_h = self.image.shape[0] / 2.0

    def score_at(self, cleaned: np.ndarray, x_page: float, y_page: float) -> float:
        templ = (255.0 - self.image).astype(np.float32)
        y0 = int(round(y_page - self.half_h))
        x0 = int(round(x_page - self.half_w))
        y1 = y0 + templ.shape[0]
        x1 = x0 + templ.shape[1]
        if y0 < 0 or x0 < 0 or y1 > cleaned.shape[0] or x1 > cleaned.shape[1]:
            return 0.0
        patch = (255.0 - cleaned[y0:y1, x0:x1]).astype(np.float32)
        if patch.shape != templ.shape:
            return 0.0
        score = cv2.matchTemplate(patch, templ, cv2.TM_CCOEFF_NORMED)
        return float(score[0, 0])
