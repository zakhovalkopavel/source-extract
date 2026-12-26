"""Load the page raster and the plot crop of one marker figure."""

from __future__ import annotations

import numpy as np
from PIL import Image

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigurePlotImage:
    """Page RGB, gray, and plot box of one working figure."""

    def load(self, figure_id: str) -> tuple[np.ndarray, np.ndarray, tuple[int, int, int, int]]:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        page = Image.open(FigureCalibrator().page_image(figure_id)).convert("RGB")
        rgb = np.array(page)
        gray = np.array(page.convert("L"))
        return rgb, gray, config.plot_box
