"""Grid suppressor clears grid ink and keeps a marker that crosses a grid line."""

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


def test_grid_suppressor_keeps_a_marker_that_crosses_a_grid_line() -> None:
    gray = np.full((40, 80), 255, dtype=np.uint8)
    gray[20, 5:70] = 0
    gray[16:25, 30:38] = 0
    cleaned = GridSuppressor().suppress(gray, (0, 0, 80, 40))
    assert int((cleaned[16:25, 30:38] < 140).sum()) == 72
    assert int((cleaned[20, 5:26] < 140).sum()) == 0
    assert int((cleaned[20, 42:70] < 140).sum()) == 0


def test_grid_suppressor_clears_a_light_grid_line() -> None:
    gray = np.full((40, 80), 255, dtype=np.uint8)
    gray[20, 5:70] = 170
    gray[10:16, 30:36] = 0
    cleaned = GridSuppressor().suppress(gray, (0, 0, 80, 40))
    assert int((cleaned[20, 5:70] < 190).sum()) == 0
    assert int((cleaned[10:16, 30:36] < 140).sum()) == 36
