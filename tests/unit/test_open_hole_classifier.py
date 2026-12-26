"""A closed circular hole is rounder than a closed triangular hole."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.open_hole_classifier import OpenHoleClassifier


def test_closed_circle_hole_looks_round_and_triangle_does_not() -> None:
    circle = np.full((40, 40), 255, dtype=np.uint8)
    yy, xx = np.ogrid[:40, :40]
    ring = (xx - 20) ** 2 + (yy - 20) ** 2
    circle[(ring >= 25) & (ring <= 49)] = 0
    triangle = np.full((40, 40), 255, dtype=np.uint8)
    triangle[28, 12:29] = 0
    for step in range(9):
        triangle[28 - step, 12 + step] = 0
        triangle[28 - step, 28 - step] = 0
    classifier = OpenHoleClassifier()
    assert classifier.looks_round(circle, 20, 20)
    assert not classifier.looks_round(triangle, 20, 23)
    centre = classifier.centre(circle, 20, 20)
    assert centre is not None
    assert abs(centre[0] - 20) <= 1
    assert abs(centre[1] - 20) <= 1
    moved = classifier.recentre_cover(circle, 16, 20)
    assert abs(moved[0] - 20) <= 2
    assert abs(moved[1] - 20) <= 2
