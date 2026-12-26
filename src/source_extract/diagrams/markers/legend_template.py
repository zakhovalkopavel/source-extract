"""source_extract.diagrams.markers.legend_template — Crop one legend marker as a match template."""

from __future__ import annotations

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
