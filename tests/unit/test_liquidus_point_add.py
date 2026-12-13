"""Add point on a water-salt curve uses the two nearest anchors."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_point_add import add_liquidus_point
from source_extract.review.session_view import _build_view


def _session() -> dict:
    return {
        "id": "liquidus-add",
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
                    "points": [[20.0, 40.0], [30.0, 80.0], [40.0, 120.0]],
                    "fits": [
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 2,
                            "coefficients": [40.0, 0.0, 0.4],
                            "from": [20.0, 40.0],
                            "to": [30.0, 80.0],
                            "maxDeviation_px": 0.0,
                        },
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 1,
                            "coefficients": [-40.0, 4.0],
                            "from": [30.0, 80.0],
                            "to": [40.0, 120.0],
                            "maxDeviation_px": 0.0,
                        },
                    ],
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


def test_add_between_nearest_anchors(monkeypatch) -> None:
    session = _session()
    monkeypatch.setattr("source_extract.review.liquidus_point_add.save_session", lambda _session: None)
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    pixel = axes.to_pixel(25.0, 70.0)
    added = add_liquidus_point(session, contour_index=0, image_pixel=list(pixel))
    points = added["draft"]["liquidus"][0]["points"]
    assert points[0] == [20.0, 40.0]
    assert points[1] == [25.0, 70.0]
    assert points[2] == [30.0, 80.0]
    assert points[3] == [40.0, 120.0]
    assert len(added["draft"]["liquidus"][0]["fits"]) == 3
    assert added["draft"]["liquidus"][0]["fits"][2]["from"] == [30.0, 80.0]
    view = _build_view(added)
    assert len(view["liquidus"][0]["handles"]) == 4


def test_add_past_nearer_end_continues_curve(monkeypatch) -> None:
    session = _session()
    monkeypatch.setattr("source_extract.review.liquidus_point_add.save_session", lambda _session: None)
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    pixel = axes.to_pixel(46.0, 150.0)
    added = add_liquidus_point(session, contour_index=0, image_pixel=list(pixel))
    points = added["draft"]["liquidus"][0]["points"]
    assert points[-2] == [40.0, 120.0]
    assert points[-1] == [46.0, 150.0]
    assert len(points) == 4
    assert added["draft"]["liquidus"][0]["fits"][-1]["to"] == [46.0, 150.0]
    assert added["draft"]["liquidus"][0]["fits"][0]["from"] == [20.0, 40.0]


def test_add_refits_new_spans_on_the_printed_stroke(monkeypatch) -> None:
    session = _session()
    monkeypatch.setattr("source_extract.review.liquidus_point_add.save_session", lambda _session: None)
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    stroke = []
    for step in range(41):
        wt = 20.0 + step * 0.5
        temp = 40.0 + 4.0 * (wt - 20.0) + 0.15 * (wt - 30.0) ** 2
        stroke.append(axes.to_pixel(wt, temp))
    image_path = Path("/app/reports/liquidus-add-stroke.png")
    image_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("L", (700, 500), 255)
    draw = ImageDraw.Draw(canvas)
    draw.line(stroke, fill=0, width=3)
    canvas.save(image_path)
    session["image"]["path"] = str(image_path)
    session["draft"]["liquidus"][0]["points"] = [
        [20.0, 40.0 + 0.15 * 10.0**2],
        [40.0, 40.0 + 4.0 * 20.0 + 0.15 * 10.0**2],
    ]
    session["draft"]["liquidus"][0]["fits"] = []
    click = axes.to_pixel(30.0, 40.0 + 4.0 * 10.0)
    added = add_liquidus_point(session, contour_index=0, image_pixel=list(click))
    points = added["draft"]["liquidus"][0]["points"]
    assert points[1][0] == 30.0
    for fit in added["draft"]["liquidus"][0]["fits"]:
        fitted = evaluate_fit(fit, axes)
        worst = 0.0
        for pixel in fitted:
            gap = min(((pixel[0] - sample[0]) ** 2 + (pixel[1] - sample[1]) ** 2) ** 0.5 for sample in stroke)
            worst = max(worst, gap)
        assert worst <= 5.0
        data = [axes.to_data(*pixel) for pixel in fitted]
        weights = [item[0] for item in data]
        assert min(weights) >= float(fit["from"][0]) - 0.4
        assert max(weights) <= float(fit["to"][0]) + 0.4
