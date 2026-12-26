"""Crop the printed legend sign of one series."""

from __future__ import annotations

from io import BytesIO

from PIL import Image

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigureLegendCrop:
    """PNG bytes of one legend box on the page image."""

    def png(self, figure_id: str, series_id: str) -> bytes:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        box = None
        for series in config.series:
            if series.series_id == series_id:
                box = series.legend_box
                break
        if box is None:
            raise FileNotFoundError(series_id)
        page = Image.open(FigureCalibrator().page_image(figure_id)).convert("RGB")
        crop = page.crop(box)
        buffer = BytesIO()
        crop.save(buffer, format="PNG")
        return buffer.getvalue()
