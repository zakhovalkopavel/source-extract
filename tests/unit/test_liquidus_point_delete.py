"""Deleting a water-salt anchor refits the joined span on the printed stroke."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_seed import delete_liquidus_points


def test_delete_junction_end_refits_the_section(monkeypatch) -> None:
    monkeypatch.setattr("source_extract.review.liquidus_seed.save_session", lambda _session: None)
    session = _curved_session()
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    end = axes.to_pixel(40.0, 135.0)
    session["draft"]["invariantPoints"] = [
        {
            "id": "mgcl2-end",
            "temperature_C": 135.0,
            "liquid_wt": {"H2O": 60.0, "MgCl2": 40.0},
            "sources": [{"pixel": [float(end[0]), float(end[1])]}],
        }
    ]
    session["draft"]["liquidus"][0]["from"] = "start"
    session["draft"]["liquidus"][0]["to"] = "mgcl2-end"
    session["draft"]["liquidus"][0]["points"] = [[20.0, 55.0], [38.0, 120.0]]
    delete_liquidus_points(session, contour_index=0, point_indices=[1])
    branch = session["draft"]["liquidus"][0]
    assert len(session["draft"]["liquidus"]) == 1
    assert branch["points"][0] == [20.0, 55.0]
    assert branch["points"][1] == [40.0, 135.0]
    assert branch["fits"]


def test_delete_liquidus_anchor_keeps_printed_curve(monkeypatch) -> None:
    monkeypatch.setattr("source_extract.review.liquidus_seed.save_session", lambda _session: None)
    session = _curved_session()
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    stroke = session.pop("_stroke")
    delete_liquidus_points(session, contour_index=0, point_indices=[1])
    branch = session["draft"]["liquidus"][0]
    assert branch["points"] == [[20.0, 55.0], [40.0, 135.0]]
    assert len(branch["fits"]) == 1
    fit = branch["fits"][0]
    assert fit["degree"] > 1
    fitted = evaluate_fit(fit, axes)
    worst = 0.0
    for pixel in fitted:
        gap = min(((pixel[0] - sample[0]) ** 2 + (pixel[1] - sample[1]) ** 2) ** 0.5 for sample in stroke)
        worst = max(worst, gap)
    assert worst <= 5.0
    assert _bow(fitted) > 6.0


def _curved_session() -> dict:
    session = {
        "id": "liquidus-delete",
        "systemId": "h2o-mgcl2",
        "draft": {
            "system": "H2O-MgCl2",
            "components": ["H2O", "MgCl2"],
            "digitization": {
                "axes": {
                    "xComponent": "MgCl2",
                    "otherComponent": "H2O",
                    "x": {"values": [0.0, 50.0], "pixels": [100.0, 600.0]},
                    "y": {"values": [200.0, 0.0], "pixels": [50.0, 450.0]},
                    "bottomSlope": 0.0,
                    "leftSlope": 0.0,
                    "refPixel": [100.0, 450.0],
                }
            },
            "invariantPoints": [],
            "liquidus": [
                {
                    "phase": "MgCl2·6H2O",
                    "points": [[20.0, 55.0], [30.0, 80.0], [40.0, 135.0]],
                    "fits": [],
                    "construction": "stroke",
                }
            ],
            "boundaryCurves": [],
            "isotherms": [],
        },
        "image": {"pageOrigin": [0.0, 0.0]},
        "provenance": {"points": {}, "liquidus": {}},
        "undo": [],
        "nodes": [],
    }
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    stroke = []
    for step in range(41):
        wt = 20.0 + step * 0.5
        temp = 40.0 + 4.0 * (wt - 20.0) + 0.15 * (wt - 30.0) ** 2
        stroke.append(axes.to_pixel(wt, temp))
    image_path = Path("/app/reports/liquidus-delete-stroke.png")
    image_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("L", (700, 500), 255)
    ImageDraw.Draw(canvas).line(stroke, fill=0, width=3)
    canvas.save(image_path)
    session["image"]["path"] = str(image_path)
    session["_stroke"] = stroke
    return session


def _bow(pixels) -> float:
    start, end = pixels[0], pixels[-1]
    chord = ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5 or 1.0
    worst = 0.0
    for pixel in pixels:
        gap = abs((end[0] - start[0]) * (start[1] - pixel[1]) - (start[0] - pixel[0]) * (end[1] - start[1])) / chord
        worst = max(worst, gap)
    return worst
