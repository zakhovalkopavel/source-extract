"""An open centre stays only when most rays hit the outline."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.open_ray_check import OpenRayCheck


def test_open_ray_check_keeps_a_ring_and_drops_a_gap() -> None:
    ring = np.full((40, 40), 255, dtype=np.uint8)
    yy, xx = np.ogrid[:40, :40]
    circle = (xx - 20) ** 2 + (yy - 20) ** 2
    ring[(circle >= 25) & (circle <= 49)] = 0
    gap = np.full((40, 40), 255, dtype=np.uint8)
    gap[20, 8:14] = 0
    check = OpenRayCheck()
    assert check.accepts(ring, 20, 20)
    assert not check.accepts(gap, 20, 20)
