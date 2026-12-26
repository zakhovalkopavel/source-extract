"""source_extract.diagrams.markers.axis_tick — One labelled axis tick."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AxisTick:
    """Pixel of a labelled tick and the printed value at that tick."""

    pixel: float
    value: float
