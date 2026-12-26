"""
source_extract.diagrams.markers.marker_plot_config_loader — Load a marker-plot config JSON.
"""

from __future__ import annotations

import json
from pathlib import Path

from source_extract.diagrams.markers.axis_tick import AxisTick
from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.series_config import SeriesConfig


class MarkerPlotConfigLoader:
    """Read one marker-plot config JSON into a MarkerPlotConfig."""

    def load(self, path: Path) -> MarkerPlotConfig:
        raw = json.loads(path.read_text())
        series = tuple(
            SeriesConfig(
                series_id=str(item["id"]),
                shape=MarkerShape(str(item["shape"])),
                legend_box=self._box(item["legendBox"]),
            )
            for item in raw["series"]
        )
        return MarkerPlotConfig(
            figure_id=str(raw["id"]),
            ref_key=str(raw["ref"]),
            page_image=Path(str(raw["pageImage"])),
            plot_box=self._box(raw["plotBox"]),
            series=series,
            x_ticks=self._ticks(raw["xTicks"]),
            y_ticks=self._ticks(raw["yTicks"]),
            x_name=str(raw["xName"]),
            y_name=str(raw["yName"]),
            log_x=bool(raw.get("logX", True)),
            log_y=bool(raw.get("logY", True)),
            skip_template_boxes=bool(raw.get("skipTemplateBoxes", True)),
        )

    def _box(self, values: list[int]) -> tuple[int, int, int, int]:
        if len(values) != 4:
            raise ValueError("a box needs four integers")
        return int(values[0]), int(values[1]), int(values[2]), int(values[3])

    def _ticks(self, rows: list[list[float]]) -> tuple[AxisTick, ...]:
        return tuple(AxisTick(pixel=float(row[0]), value=float(row[1])) for row in rows)
