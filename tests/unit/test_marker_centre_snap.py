"""Triangle snap moves a nearby peak onto the drawn triangle centre."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.marker_centre_snap import MarkerCentreSnap
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.triangle_shape_check import TriangleShapeCheck


def test_triangle_snap_moves_onto_an_open_triangle() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    gray[28, 12:29] = 0
    for step in range(9):
        gray[28 - step, 12 + step] = 0
        gray[28 - step, 28 - step] = 0
    check = TriangleShapeCheck()
    assert check.accepts(gray, 20, 23, 6, False, False)
    snapped_x, snapped_y = MarkerCentreSnap().snap(
        gray, MarkerShape.OPEN_TRIANGLE, 20, 21, 6
    )
    assert check.accepts(gray, snapped_x, snapped_y, 6, False, False)
    assert abs(snapped_x - 20) <= 2
    assert abs(snapped_y - 23) <= 2
