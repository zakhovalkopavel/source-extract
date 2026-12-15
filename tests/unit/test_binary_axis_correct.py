"""A corrected temperature tick remaps stored binary points."""

from __future__ import annotations

from source_extract.review.binary_axis_correct import correct_y_tick
from source_extract.review.binary_axes import axes_from_digitization


def _session() -> dict:
    return {
        "id": "axis-correct",
        "systemId": "nano2",
        "draft": {
            "system": "NaNO2-H2O",
            "components": ["H2O", "NaNO2"],
            "digitization": {
                "axes": {
                    "xComponent": "NaNO2",
                    "otherComponent": "H2O",
                    "x": {"values": [0.0, 60.0], "pixels": [120.0, 600.0]},
                    "y": {"values": [20.0, 0.0], "pixels": [956.0, 1043.6]},
                    "bottomSlope": 0.0,
                    "leftSlope": 0.0,
                    "refPixel": [120.0, 1348.0],
                }
            },
            "invariantPoints": [
                {
                    "id": "nano2-j1",
                    "temperature_C": -47,
                    "liquid_wt": {"H2O": 72.3, "NaNO2": 27.7},
                    "sources": [{"pixel": [350.0, 1250.0]}],
                }
            ],
            "liquidus": [
                {
                    "phase": "ice",
                    "points": [[0.4, -16.1], [25.8, -47.0]],
                    "fits": [],
                }
            ],
        },
        "image": {"pageOrigin": [0.0, 0.0]},
        "provenance": {"points": {}, "liquidus": {}},
        "undo": [],
    }


def test_zero_tick_on_the_printed_row_reads_zero(monkeypatch) -> None:
    session = _session()
    monkeypatch.setattr("source_extract.review.binary_axis_correct.save_session", lambda _session: None)
    monkeypatch.setattr(
        "source_extract.review.binary_axis_correct.refresh_liquidus_fits",
        lambda _session, _branch: None,
    )
    corrected = correct_y_tick(session, image_pixel=[130.0, 1114.0], temperature=0.0)
    axes = corrected["draft"]["digitization"]["axes"]["y"]
    assert axes["values"] == [20.0, 0.0]
    assert abs(axes["pixels"][1] - 1114.0) < 0.01
    ice = corrected["draft"]["liquidus"][0]["points"][0]
    assert ice == [0.0, 0.0]
    assert corrected["draft"]["invariantPoints"][0]["temperature_C"] < -10


def test_zero_tick_moves_l0_0_to_pure_water_at_zero(monkeypatch) -> None:
    session = _session()
    session["draft"]["liquidus"][0]["points"] = [[12.5, -8.0], [25.8, -47.0]]
    monkeypatch.setattr("source_extract.review.binary_axis_correct.save_session", lambda _session: None)

    def refresh(_session, branch) -> None:
        # Simulate a stroke refit that would otherwise leave the first anchor off water.
        points = branch.get("points") or []
        if points:
            points[0] = [12.5, -1.0]

    monkeypatch.setattr(
        "source_extract.review.binary_axis_correct.refresh_liquidus_fits",
        refresh,
    )
    corrected = correct_y_tick(session, image_pixel=[130.0, 1114.0], temperature=0.0)
    ice = corrected["draft"]["liquidus"][0]["points"][0]
    assert ice == [0.0, 0.0]
    axes = axes_from_digitization(corrected["draft"])
    assert axes is not None
    _px, py = axes.to_pixel(ice[0], ice[1])
    assert abs(py - 1114.0) < 1.0
