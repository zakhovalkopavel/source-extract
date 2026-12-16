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


def test_leaned_tick_click_stores_left_frame_y_level(monkeypatch) -> None:
    """A click off the left frame uses bottomSlope and shifts the whole scale."""
    session = _session()
    axes = session["draft"]["digitization"]["axes"]
    axes["bottomSlope"] = 0.01
    axes["refPixel"] = [120.0, 1348.0]
    monkeypatch.setattr("source_extract.review.binary_axis_correct.save_session", lambda _session: None)
    monkeypatch.setattr(
        "source_extract.review.binary_axis_correct.refresh_liquidus_fits",
        lambda _session, _branch: None,
    )
    # Click 200 px right of the left frame: raw y=500 → level = 500 - 0.01*(320-120) = 498
    corrected = correct_y_tick(session, image_pixel=[320.0, 500.0], temperature=40.0)
    mapped = axes_from_digitization(corrected["draft"])
    assert mapped is not None
    px, py = mapped.to_pixel(0.0, 40.0)
    _x_level, y_level = mapped.level(px, py)
    assert abs(px - 320.0) < 0.05
    assert abs(y_level - 498.0) < 0.05
    y_pixels = corrected["draft"]["digitization"]["axes"]["y"]["pixels"]
    assert abs((y_pixels[1] - y_pixels[0]) - (1043.6 - 956.0)) < 0.01


def test_click_shifts_composition_for_a_partial_plot(monkeypatch) -> None:
    """A plot that starts at 12% salt uses that wt% as the temperature-axis point."""
    session = _session()
    monkeypatch.setattr("source_extract.review.binary_axis_correct.save_session", lambda _session: None)
    monkeypatch.setattr(
        "source_extract.review.binary_axis_correct.refresh_liquidus_fits",
        lambda _session, _branch: None,
    )
    corrected = correct_y_tick(
        session,
        image_pixel=[200.0, 1114.0],
        temperature=0.0,
        composition_wt=12.0,
    )
    mapped = axes_from_digitization(corrected["draft"])
    assert mapped is not None
    px, py = mapped.to_pixel(12.0, 0.0)
    assert abs(px - 200.0) < 0.05
    assert abs(py - 1114.0) < 0.05
    assert corrected["draft"]["liquidus"][0]["points"][0] == [12.0, 0.0]


def test_hundred_tick_pins_boiling_water_end(monkeypatch) -> None:
    session = _session()
    session["draft"]["liquidus"] = [
        {"phase": "ice", "points": [[0.0, 0.0], [20.0, -10.0]], "fits": []},
        {
            "phase": "boiling",
            "points": [[60.0, 120.0], [17.7, 108.2], [0.8, 100.0]],
            "fits": [],
        },
    ]
    session["draft"]["digitization"]["axes"]["y"] = {
        "values": [120.0, 100.0, 0.0],
        "pixels": [200.0, 360.0, 1100.0],
    }
    monkeypatch.setattr("source_extract.review.binary_axis_correct.save_session", lambda _session: None)
    monkeypatch.setattr(
        "source_extract.review.binary_axis_correct.refresh_liquidus_fits",
        lambda _session, _branch: None,
    )
    corrected = correct_y_tick(session, image_pixel=[120.0, 360.0], temperature=100.0)
    boiling = corrected["draft"]["liquidus"][1]["points"][-1]
    assert boiling == [0.0, 100.0]
