"""source_extract.diagrams.markers.marker_ink — Local ink measures around a marker centre."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class MarkerInk:
    """Ink fraction on the page and the cleaned ink left inside a template."""

    def fraction(
        self,
        gray: np.ndarray,
        x_page: float,
        y_page: float,
        shape: tuple[int, ...],
    ) -> float:
        half_h = shape[0] / 2.0
        half_w = shape[1] / 2.0
        y0 = max(0, int(round(y_page - half_h)))
        x0 = max(0, int(round(x_page - half_w)))
        y1 = min(gray.shape[0], int(round(y_page + half_h)))
        x1 = min(gray.shape[1], int(round(x_page + half_w)))
        patch = gray[y0:y1, x0:x1]
        if patch.size == 0:
            return 0.0
        threshold = float(MARKER_READ_LIMITS["ink_threshold"])
        return float((patch < threshold).mean())

    def cleaned_ratio(
        self,
        cleaned: np.ndarray,
        templ: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> float:
        threshold = float(MARKER_READ_LIMITS["ink_threshold"])
        templ_ink = int((templ < threshold).sum())
        if templ_ink == 0:
            return 0.0
        y0 = max(0, int(round(y_page - templ.shape[0] / 2.0)))
        x0 = max(0, int(round(x_page - templ.shape[1] / 2.0)))
        y1 = min(cleaned.shape[0], y0 + templ.shape[0])
        x1 = min(cleaned.shape[1], x0 + templ.shape[1])
        patch = cleaned[y0:y1, x0:x1]
        return float((patch < threshold).sum()) / float(templ_ink)
