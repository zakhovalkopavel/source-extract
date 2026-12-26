"""Plus arm check keeps a drawn plus and drops a grid crossing."""

from __future__ import annotations

import numpy as np

from source_extract.diagrams.markers.plus_arm_check import PlusArmCheck


def test_plus_arm_check_keeps_a_short_plus() -> None:
    gray = np.full((40, 40), 255, dtype=np.uint8)
    gray[20, 12:29] = 0
    gray[12:29, 20] = 0
    assert PlusArmCheck().accepts(gray, 20.0, 20.0)


def test_plus_arm_check_drops_a_grid_crossing() -> None:
    gray = np.full((80, 80), 255, dtype=np.uint8)
    gray[40, 5:75] = 0
    gray[5:75, 40] = 0
    assert not PlusArmCheck().accepts(gray, 40.0, 40.0)


def test_plus_arm_check_keeps_a_plus_on_one_grid_line() -> None:
    gray = np.full((80, 80), 255, dtype=np.uint8)
    gray[40, 5:75] = 0
    gray[32:49, 40] = 0
    assert PlusArmCheck().accepts(gray, 40.0, 40.0)


def test_plus_arm_check_drops_a_bare_grid_line() -> None:
    gray = np.full((80, 80), 255, dtype=np.uint8)
    gray[40, 5:75] = 0
    gray[39:42, 38:43] = 0
    assert not PlusArmCheck().accepts(gray, 40.0, 40.0)


def test_plus_arm_check_drops_a_broken_grid_crossing() -> None:
    gray = np.full((80, 80), 255, dtype=np.uint8)
    gray[40, 5:75] = 0
    for y in range(8, 73, 6):
        gray[y : y + 3, 40] = 0
    assert not PlusArmCheck().accepts(gray, 40.0, 40.0)
