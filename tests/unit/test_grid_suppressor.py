"""Grid suppressor clears long runs and keeps a short marker stroke."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.grid_suppressor import GridSuppressor


def test_grid_suppressor_clears_a_long_rule_and_keeps_a_short_mark() -> None:
    gray = np.full((40, 80), 255, dtype=np.uint8)
    gray[20, 5:70] = 0
    gray[10:16, 30:36] = 0
    cleaned = GridSuppressor().suppress(gray, (0, 0, 80, 40))
    assert int((cleaned[20, 5:70] < 140).sum()) == 0
    assert int((cleaned[10:16, 30:36] < 140).sum()) == 36
