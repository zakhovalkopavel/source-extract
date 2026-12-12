"""
source_extract.diagrams.tracing.trim_axis_run — Drop an axis-only run before the drawn curve leaves the axis.
"""
from __future__ import annotations

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.models.binary_calibration import BinaryCalibration


def trim_axis_run(
    pixels: list[tuple[float, float]],
    calibration: BinaryCalibration,
) -> list[tuple[float, float]]:
    """Keep the axis–curve crossing when a stroke starts by walking the temperature axis.

    The printed end-member sits on the axis. The tracer can follow that axis
    until the curve leaves it. Points on the axis before the crossing are not
    part of the curve.
    """
    if len(pixels) < 3:
        return list(pixels)
    trimmed = _trim_start(list(pixels), calibration)
    return list(reversed(_trim_start(list(reversed(trimmed)), calibration)))


def _trim_start(pixels: list[tuple[float, float]], calibration: BinaryCalibration) -> list[tuple[float, float]]:
    cut = _axis_cut(pixels, calibration)
    return pixels[cut:] if cut else pixels


def _axis_cut(pixels: list[tuple[float, float]], calibration: BinaryCalibration) -> int:
    """Index of the crossing, or 0 when this end is not an axis walk."""
    band = float(CURVE_FIT["axisBandPx"])
    approach = float(CURVE_FIT["axisApproachPx"])
    min_run = float(CURVE_FIT["axisMinRunPx"])
    start_level = calibration.level(*pixels[0])[0]
    axis_levels = (calibration.x.pixels[0], calibration.x.pixels[-1])
    if min(abs(start_level - axis) for axis in axis_levels) > approach:
        return 0
    last_on = 0
    for index, point in enumerate(pixels):
        if abs(calibration.level(*point)[0] - start_level) <= band:
            last_on = index
            continue
        break
    if last_on <= 0 or last_on + 1 >= len(pixels):
        return 0
    if abs(pixels[last_on][1] - pixels[0][1]) < min_run:
        return 0
    return last_on
