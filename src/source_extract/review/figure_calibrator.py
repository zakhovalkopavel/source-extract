"""Recalibrate a marker-plot mark from its page pixel."""

from __future__ import annotations

from pathlib import Path

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.diagrams.markers.plot_axis import PlotAxis
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigureCalibrator:
    """Map a page pixel onto the labelled axes of one figure."""

    def apply(self, figure_id: str, mark: dict) -> dict:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        x_axis = PlotAxis(config.x_ticks, config.log_x)
        y_axis = PlotAxis(config.y_ticks, config.log_y)
        x_page = float(mark["xPage"])
        y_page = float(mark["yPage"])
        updated = dict(mark)
        updated["xPage"] = x_page
        updated["yPage"] = y_page
        updated["xValue"] = x_axis.value_at(x_page)
        updated["yValue"] = y_axis.value_at(y_page)
        updated["xUncertainty"] = x_axis.uncertainty(x_page)
        updated["yUncertainty"] = y_axis.uncertainty(y_page)
        return updated

    def page_image(self, figure_id: str) -> Path:
        """Return the page kept beside the dataset, or the working page before Confirm."""
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        stored = FigureReviewPaths.stored_pages_dir(figure_id) / config.page_image.name
        if stored.is_file():
            return stored
        return self.working_page_image(figure_id)

    def working_page_image(self, figure_id: str) -> Path:
        """Return the page raster named by the config in the working folders."""
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        page = config.page_image
        if page.is_file():
            return page
        fallback = FigureReviewPaths.pipeline_dir() / f"{figure_id}-page.png"
        if fallback.is_file():
            return fallback
        raise FileNotFoundError(f"page image missing for {figure_id}")
