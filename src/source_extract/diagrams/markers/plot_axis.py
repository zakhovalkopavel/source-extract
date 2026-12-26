"""source_extract.diagrams.markers.plot_axis — Piecewise log or linear interpolation between labelled ticks."""

from __future__ import annotations

import math

from source_extract.diagrams.markers.axis_tick import AxisTick
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS


class PlotAxis:
    """Map a page pixel to a printed axis value.

    Marks outside the labelled ticks use the nearest labelled pair.
    """

    def __init__(self, ticks: tuple[AxisTick, ...], logarithmic: bool) -> None:
        if len(ticks) < 2:
            raise ValueError("an axis needs at least two labelled ticks")
        self._ticks = tuple(sorted(ticks, key=lambda tick: tick.pixel))
        self._logarithmic = logarithmic
        if logarithmic and any(tick.value <= 0 for tick in self._ticks):
            raise ValueError("a logarithmic axis needs positive tick values")

    def value_at(self, pixel: float) -> float:
        left, right = self._pair(pixel)
        span = right.pixel - left.pixel
        if span == 0:
            raise ValueError("two labelled ticks share one pixel")
        fraction = (pixel - left.pixel) / span
        if self._logarithmic:
            log_value = math.log(left.value) + fraction * (
                math.log(right.value) - math.log(left.value)
            )
            return math.exp(log_value)
        return left.value + fraction * (right.value - left.value)

    def uncertainty(self, pixel: float) -> float:
        delta = float(MARKER_READ_LIMITS["uncertainty_px"])
        high = self.value_at(pixel + delta)
        low = self.value_at(pixel - delta)
        return abs(high - low) / 2.0

    def _pair(self, pixel: float) -> tuple[AxisTick, AxisTick]:
        ticks = self._ticks
        if pixel <= ticks[0].pixel:
            return ticks[0], ticks[1]
        if pixel >= ticks[-1].pixel:
            return ticks[-2], ticks[-1]
        for index in range(len(ticks) - 1):
            if ticks[index].pixel <= pixel <= ticks[index + 1].pixel:
                return ticks[index], ticks[index + 1]
        return ticks[-2], ticks[-1]
