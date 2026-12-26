"""
source_extract.diagrams.markers.marker_plot_config — MarkerPlotConfig for one marker plot.

Refs
----
  The page image, ticks, and legend boxes come from the cited work.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from source_extract.diagrams.markers.axis_tick import AxisTick
from source_extract.diagrams.markers.series_config import SeriesConfig


@dataclass(frozen=True)
class MarkerPlotConfig:
    """Crop, labelled ticks, and legend boxes of one marker figure."""

    figure_id: str
    ref_key: str
    page_image: Path
    plot_box: tuple[int, int, int, int]
    series: tuple[SeriesConfig, ...]
    x_ticks: tuple[AxisTick, ...]
    y_ticks: tuple[AxisTick, ...]
    x_name: str
    y_name: str
    log_x: bool
    log_y: bool
    skip_template_boxes: bool = True
