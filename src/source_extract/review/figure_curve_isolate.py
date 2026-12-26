"""Copy a plot crop and fill markers, rules, and hatch so curves remain."""

from __future__ import annotations

import numpy as np
from PIL import Image

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS
from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_hatch_fill import FigureHatchFill
from source_extract.review.figure_marker_fill import FigureMarkerFill
from source_extract.review.figure_plot_image import FigurePlotImage
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_rule_fill import FigureRuleFill


class FigureCurveIsolate:
    """Working isolation image and the remaining curve-ink mask."""

    def isolate(self, figure_id: str, marks: list[dict]) -> tuple[np.ndarray, np.ndarray]:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        rgb, gray, plot_box = FigurePlotImage().load(figure_id)
        work = rgb.copy()
        filled = np.zeros(gray.shape, dtype=np.uint8)
        series_ids = [series.series_id for series in config.series]
        FigureMarkerFill().apply(work, filled, marks, series_ids)
        FigureRuleFill().apply(work, gray, filled, plot_box)
        FigureHatchFill().apply(work, gray, filled, plot_box)
        ink_thr = int(FIGURE_REVIEW_LIMITS["ink_threshold"])
        remaining = ((gray < ink_thr) & (filled == 0)).astype(np.uint8)
        x0, y0, x1, y1 = plot_box
        plot = np.zeros(gray.shape, dtype=np.uint8)
        plot[y0:y1, x0:x1] = 1
        remaining = remaining & plot
        path = FigureReviewPaths.isolate_path(figure_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(work).save(path)
        return remaining, work
