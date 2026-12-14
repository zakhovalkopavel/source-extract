"""Round a temperature read from a plotted diagram."""

from __future__ import annotations


def round_plot_temperature(value: float | int) -> float | int:
    """Keep one decimal. A whole degree stays an integer."""
    rounded = round(float(value), 1)
    if rounded == int(rounded):
        return int(rounded)
    return rounded
