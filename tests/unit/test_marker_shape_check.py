"""Shape check accepts a filled centre and rejects an empty one."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.marker_shape_check import MarkerShapeCheck


def test_shape_check_accepts_a_filled_centre_and_rejects_paper() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    gray[16:25, 16:25] = 0
    check = MarkerShapeCheck()
    assert check.accepts(gray, gray, MarkerShape.FILLED_CIRCLE, 20, 20, 6)
    assert not check.accepts(gray, gray, MarkerShape.FILLED_CIRCLE, 8, 8, 6)


def test_shape_check_keeps_an_open_circle_beside_a_dash() -> None:
    gray = np.full((48, 48), 255, dtype=np.uint8)
    yy, xx = np.ogrid[:48, :48]
    ring = (xx - 20) ** 2 + (yy - 20) ** 2
    gray[(ring >= 16) & (ring <= 36)] = 0
    gray[20, 30:40] = 0
    check = MarkerShapeCheck()
    assert check.accepts(gray, gray, MarkerShape.OPEN_CIRCLE, 20, 20, 5)


def test_shape_check_keeps_an_open_square_and_drops_a_dash() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    gray[14:27, 14] = 0
    gray[14:27, 26] = 0
    gray[14, 14:27] = 0
    gray[26, 14:27] = 0
    check = MarkerShapeCheck()
    assert check.accepts(gray, gray, MarkerShape.OPEN_SQUARE, 20, 20, 6)
    dash = np.full((40, 40), 255, dtype=np.uint8)
    dash[20, 10:30] = 0
    assert not check.accepts(dash, dash, MarkerShape.OPEN_SQUARE, 20, 20, 6)


def test_shape_check_keeps_an_open_triangle() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    gray[28, 12:29] = 0
    for step in range(9):
        gray[28 - step, 12 + step] = 0
        gray[28 - step, 28 - step] = 0
    check = MarkerShapeCheck()
    assert check.accepts(gray, gray, MarkerShape.OPEN_TRIANGLE, 20, 23, 6)


def test_shape_check_keeps_an_x_and_drops_a_dash() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    for step in range(-6, 7):
        gray[20 + step, 20 + step] = 0
        gray[20 + step, 20 - step] = 0
    check = MarkerShapeCheck()
    assert check.accepts(gray, gray, MarkerShape.OTHER, 20, 20, 6)
    dash = np.full((40, 40), 255, dtype=np.uint8)
    dash[20, 8:33] = 0
    assert not check.accepts(dash, dash, MarkerShape.OTHER, 20, 20, 6)
    hatch = np.full((40, 40), 255, dtype=np.uint8)
    for step in range(-12, 13):
        hatch[20 + step, 20 + step] = 0
    assert not check.accepts(hatch, hatch, MarkerShape.OTHER, 20, 20, 6)
    short = np.full((40, 40), 255, dtype=np.uint8)
    for step in range(-4, 5):
        short[20 + step, 20 + step] = 0
    assert not check.accepts(short, short, MarkerShape.OTHER, 20, 20, 6)
    blob = np.full((40, 40), 255, dtype=np.uint8)
    blob[16:25, 16:25] = 40
    templ = np.full((16, 16), 255, dtype=np.uint8)
    for step in range(-5, 6):
        templ[8 + step, 8 + step] = 0
        templ[8 + step, 8 - step] = 0
    assert not check.accepts(blob, blob, MarkerShape.OTHER, 20, 20, 6, templ)
    assert check.accepts(gray, gray, MarkerShape.OTHER, 20, 20, 6, templ)
