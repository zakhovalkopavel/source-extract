"""source_extract.diagrams.markers.series_config — One experimental series on a figure."""

from __future__ import annotations

from dataclasses import dataclass

from source_extract.diagrams.markers.marker_shape import MarkerShape


@dataclass(frozen=True)
class SeriesConfig:
    """Legend box and marker shape of one experimental series."""

    series_id: str
    shape: MarkerShape
    legend_box: tuple[int, int, int, int]
