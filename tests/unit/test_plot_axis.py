"""Piecewise log and linear interpolation for marker plots."""

from __future__ import annotations

import pytest

from source_extract.diagrams.markers.axis_tick import AxisTick
from source_extract.diagrams.markers.plot_axis import PlotAxis


def test_plot_axis_recovers_labelled_ticks() -> None:
    axis = PlotAxis(
        (AxisTick(10.0, 0.1), AxisTick(110.0, 1.0), AxisTick(210.0, 10.0)),
        True,
    )
    assert axis.value_at(10.0) == pytest.approx(0.1)
    assert axis.value_at(110.0) == pytest.approx(1.0)
    assert axis.value_at(210.0) == pytest.approx(10.0)


def test_plot_axis_extrapolates_outside_labelled_ticks() -> None:
    axis = PlotAxis(
        (AxisTick(100.0, 0.1), AxisTick(200.0, 1.0)),
        True,
    )
    left = axis.value_at(50.0)
    right = axis.value_at(250.0)
    assert left < 0.1
    assert right > 1.0


def test_linear_axis_interpolates() -> None:
    axis = PlotAxis((AxisTick(0.0, 0.0), AxisTick(100.0, 50.0)), False)
    assert axis.value_at(20.0) == pytest.approx(10.0)
