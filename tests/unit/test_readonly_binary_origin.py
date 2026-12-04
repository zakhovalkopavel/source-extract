"""Guest readonly binary drafts must not use pageOrigin [0,0] when axes exist."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from source_extract.review.session_readonly import _readonly_image_meta, build_readonly_session


def test_readonly_binary_meta_fills_missing_page_origin() -> None:
    draft = {
        "components": ["Al2O3", "CaO"],
        "diagramKind": "binary",
        "digitization": {
            "calibration": "binary",
            "axes": {
                "xComponent": "CaO",
                "otherComponent": "Al2O3",
                "x": {"values": [0, 100], "pixels": [1533.5, 3035]},
                "y": {"values": [2300, 1400], "pixels": [365, 1499]},
                "bottomSlope": 0.0,
            },
        },
        "liquidus": [],
    }

    class _FakePng:
        def __init__(self) -> None:
            self.width = 1626
            self.height = 1257
            self.text = {}

        def __enter__(self) -> _FakePng:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    with (
        patch(
            "source_extract.review.session_readonly._find_image_path",
            return_value=Path("/tmp/fake-al2o3-cao.png"),
        ),
        patch("source_extract.review.session_image_synth.Image.open", return_value=_FakePng()),
    ):
        meta = _readonly_image_meta(
            "al2o3-cao",
            draft,
            draft_kind="candidates",
            draft_stem="al2o3-cao",
        )
    assert meta["pageOrigin"] != [0, 0]
    assert meta["pageOrigin"][0] == pytest.approx(1473, abs=1)
    assert meta["pageOrigin"][1] == pytest.approx(305, abs=1)


def test_build_readonly_al2o3_cao_has_axes_origin() -> None:
    """Live dataset smoke — skip if candidate draft is absent."""
    try:
        session = build_readonly_session("al2o3-cao")
    except FileNotFoundError:
        pytest.skip("al2o3-cao draft not mounted")
    origin = session["image"]["pageOrigin"]
    assert origin != [0, 0]
    assert origin[0] > 100
    assert origin[1] > 50
