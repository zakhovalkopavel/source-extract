"""
source_extract.diagrams.markers — Working marker-plot reading for ordinary graphics.

A detector list stays a working file until every stored mark has been
checked on the overlay.
"""

from __future__ import annotations

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.marker_plot_reader import MarkerPlotReader
from source_extract.diagrams.markers.marker_read_result import MarkerReadResult

__all__ = [
    "MarkerPlotConfig",
    "MarkerPlotReader",
    "MarkerReadResult",
]
