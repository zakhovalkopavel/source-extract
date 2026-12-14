"""A crop draft with no axes still opens as an empty binary view."""

from __future__ import annotations

import pytest

from source_extract.review.session_view import _build_view


def _session(draft: dict) -> dict:
    return {
        "systemId": "h2o-nacl",
        "image": {"pageOrigin": [0, 0], "width": 100, "height": 80},
        "draft": draft,
        "provenance": {"points": {}, "liquidus": {}},
    }


def test_uncalibrated_crop_draft_opens_without_axes() -> None:
    view = _build_view(
        _session(
            {
                "components": ["H2O", "NaCl"],
                "liquidus": [],
                "invariantPoints": [],
            }
        )
    )
    assert view["diagramKind"] == "binary"
    assert view["xComponent"] == "NaCl"
    assert view["liquidus"] == []
    assert view["points"] == []


def test_geometry_without_axes_still_requires_calibration() -> None:
    with pytest.raises(ValueError, match="digitization.axes"):
        _build_view(
            _session(
                {
                    "components": ["H2O", "NaCl"],
                    "liquidus": [{"points": [[0.0, 0.0]]}],
                    "invariantPoints": [],
                }
            )
        )
