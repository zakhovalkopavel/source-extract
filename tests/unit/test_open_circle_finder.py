"""Open-circle finder keeps a drawn ring and rejects a bare grid crossing."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.grid_suppressor import GridSuppressor
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder


def test_open_circle_finder_keeps_a_ring_and_skips_a_grid_cross() -> None:
    gray = np.full((80, 80), 255, dtype=np.uint8)
    gray[10:70, 40] = 0
    gray[40, 10:70] = 0
    yy, xx = np.ogrid[:80, :80]
    ring = (xx - 22) ** 2 + (yy - 22) ** 2
    gray[(ring >= 25) & (ring <= 49)] = 0
    cleaned = GridSuppressor().suppress(gray, (0, 0, 80, 80))
    found = OpenCircleFinder().find(cleaned, (0, 0, 80, 80))
    assert any(abs(x - 22) < 3 and abs(y - 22) < 3 for x, y, _radius in found)
    assert all(abs(x - 40) > 4 or abs(y - 40) > 4 for x, y, _radius in found)


def test_open_circle_finder_rejects_a_dashed_stroke() -> None:
    gray = np.full((60, 120), 255, dtype=np.uint8)
    for x in range(8, 110, 10):
        gray[30, x : x + 5] = 0
    found = OpenCircleFinder().find(gray, (0, 0, 120, 60))
    assert found == []


def test_open_circle_finder_keeps_a_ring_beside_a_dash() -> None:
    gray = np.full((48, 64), 255, dtype=np.uint8)
    yy, xx = np.ogrid[:48, :64]
    ring = (xx - 20) ** 2 + (yy - 22) ** 2
    gray[(ring >= 16) & (ring <= 36)] = 0
    gray[22, 32:46] = 0
    found = OpenCircleFinder().find(gray, (0, 0, 64, 48))
    assert any(abs(x - 20) < 3 and abs(y - 22) < 3 for x, y, _radius in found)
    found_ring = next(
        (item for item in found if abs(item[0] - 20) < 3 and abs(item[1] - 22) < 3),
        None,
    )
    assert found_ring is not None
    assert OpenCircleFinder().round_ring(gray, found_ring[0], found_ring[1], found_ring[2])
