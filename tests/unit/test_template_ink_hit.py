"""Template ink hit is high on the legend marker and low on paper."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.template_ink_hit import TemplateInkHit


def test_template_ink_hit_scores_the_marker_above_paper() -> None:
    cleaned = np.full((40, 40), 255, dtype=np.uint8)
    cleaned[16:25, 16:25] = 0
    template = cleaned[14:27, 14:27].astype(np.float32)
    hit = TemplateInkHit()
    assert hit.score(cleaned, template, 20.0, 20.0) > 0.9
    assert hit.score(cleaned, template, 8.0, 8.0) < 0.2
