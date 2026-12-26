"""source_extract.diagrams.markers.template_ink_hit — Score how much legend ink is present."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class TemplateInkHit:
    """Fraction of template ink pixels that are ink on the cleaned plot."""

    def score(
        self,
        cleaned: np.ndarray,
        template: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> float:
        ink = float(MARKER_READ_LIMITS["ink_threshold"])
        templ_ink = template < ink
        templ_count = int(templ_ink.sum())
        if templ_count == 0:
            return 0.0
        half_h = template.shape[0] / 2.0
        half_w = template.shape[1] / 2.0
        y0 = int(round(y_page - half_h))
        x0 = int(round(x_page - half_w))
        y1 = y0 + template.shape[0]
        x1 = x0 + template.shape[1]
        if y0 < 0 or x0 < 0 or y1 > cleaned.shape[0] or x1 > cleaned.shape[1]:
            return 0.0
        patch = cleaned[y0:y1, x0:x1]
        if patch.shape != template.shape:
            return 0.0
        return float(((patch < ink) & templ_ink).sum()) / float(templ_count)
