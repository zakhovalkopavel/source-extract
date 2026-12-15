"""Water-salt review moves use binary axes, not ternary calibration corners."""

from __future__ import annotations

import math

from source_extract.review.invariant_edits import move_invariant
from source_extract.review.contour_points import move_point


def _binary_session() -> dict:
    return {
        "id": "binary-move",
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
            "invariantPoints": [
                {
                    "id": "mgcl2-6-4",
                    "temperature_C": 116.7,
                    "liquid_wt": {"H2O": 53.8, "MgCl2": 46.2},
                    "sources": [{"pixel": [562.0, 218.0]}],
                }
            ],
            "liquidus": [
                {
                    "phase": "MgCl2·6H2O",
                    "points": [[40.0, 100.0], [46.2, 116.7]],
                    "fits": [],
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


def test_move_binary_invariant_uses_axes(monkeypatch) -> None:
    session = _binary_session()
    monkeypatch.setattr("source_extract.review.invariant_edits.save_session", lambda _session: None)
    moved = move_invariant(session, point_id="mgcl2-6-4", image_pixel=[560.0, 230.0])
    inv = moved["draft"]["invariantPoints"][0]
    assert inv["sources"][0]["pixel"] == [560.0, 230.0]
    assert inv["liquid_wt"]["MgCl2"] == 46.0
    assert inv["liquid_wt"]["H2O"] == 54.0
    assert inv["temperature_C"] == 110
    from source_extract.review.session_view import _build_view

    view = _build_view(moved)
    assert view["invariants"][0]["pixel"] == [560.0, 230.0]


def test_moved_invariant_temperature_keeps_one_decimal(monkeypatch) -> None:
    session = _binary_session()
    monkeypatch.setattr("source_extract.review.invariant_edits.save_session", lambda _session: None)
    moved = move_invariant(session, point_id="mgcl2-6-4", image_pixel=[560.0, 231.25])
    inv = moved["draft"]["invariantPoints"][0]
    assert inv["temperature_C"] == 109.4


def test_move_liquidus_anchor_onto_invariant_shares_place(monkeypatch) -> None:
    session = _binary_session()
    monkeypatch.setattr("source_extract.review.contour_points.save_session", lambda _session: None)
    moved = move_point(
        session,
        contour_kind="liquidus",
        contour_index=0,
        point_index=1,
        image_pixel=[562.0, 218.0],
    )
    from source_extract.review.session_view import _build_view

    view = _build_view(moved)
    handle = view["liquidus"][0]["handles"][1]
    marker = view["invariants"][0]["pixel"]
    gap = ((handle[0] - marker[0]) ** 2 + (handle[1] - marker[1]) ** 2) ** 0.5
    assert gap <= 4.0
    assert moved["draft"]["invariantPoints"][0]["sources"][0]["pixel"] == [562.0, 218.0]


def test_move_binary_liquidus_anchor_uses_axes(monkeypatch) -> None:
    session = _binary_session()
    monkeypatch.setattr("source_extract.review.contour_points.save_session", lambda _session: None)
    moved = move_point(
        session,
        contour_kind="liquidus",
        contour_index=0,
        point_index=0,
        image_pixel=[500.0, 250.0],
    )
    point = moved["draft"]["liquidus"][0]["points"][0]
    assert point == [40.0, 100.0]
    assert moved["draft"]["liquidus"][0]["fits"]
    from source_extract.review.session_view import _build_view

    view = _build_view(moved)
    assert view["liquidus"][0]["handles"][0] == [500.0, 250.0]


def test_move_keeps_curved_liquidus_span(monkeypatch) -> None:
    session = _curved_session()
    monkeypatch.setattr("source_extract.review.contour_points.save_session", lambda _session: None)
    before = session["draft"]["liquidus"][0]["fits"][0]
    bow_before = _span_bow(session, 0)
    assert before["degree"] > 1
    assert bow_before > 8.0
    start = session["draft"]["liquidus"][0]["points"][0]
    from source_extract.review.binary_axes import axes_from_digitization

    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    start_px = axes.to_pixel(float(start[0]), float(start[1]))
    moved = move_point(
        session,
        contour_kind="liquidus",
        contour_index=0,
        point_index=0,
        image_pixel=[start_px[0] - 8.0, start_px[1] + 6.0],
    )
    fits = moved["draft"]["liquidus"][0]["fits"]
    assert any(fit["degree"] > 1 for fit in fits[:-1])
    assert all(fit["degree"] <= 4 for fit in fits[:-1])
    assert max(_span_bow(moved, index) for index in range(len(fits) - 1)) > 6.0
    untouched = session["draft"]["liquidus"][0]["fits"][1]
    assert fits[-1] == untouched


def _curved_session() -> dict:
    from source_extract.diagrams.tracing.curve_constructor import construct_curve
    from source_extract.review.binary_axes import axes_from_digitization

    session = _binary_session()
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    pixels = []
    for step in range(25):
        wt = 20.0 + step
        temp = 80.0 + 0.35 * (wt - 32.0) ** 2
        pixels.append(axes.to_pixel(wt, temp))
    built = construct_curve(pixels, axes, (20.0, 80.0 + 0.35 * 12.0**2), (44.0, 80.0 + 0.35 * 12.0**2))
    session["draft"]["liquidus"][0]["points"] = [*built.points, [48.0, 90.0]]
    session["draft"]["liquidus"][0]["fits"] = [
        *built.fits,
        {
            "kind": "explicit",
            "variable": "wt",
            "degree": 1,
            "coefficients": [0.0, 1.0],
            "from": list(built.points[-1]),
            "to": [48.0, 90.0],
            "maxDeviation_px": 0.0,
        },
    ]
    session["draft"]["liquidus"][0]["construction"] = "stroke"
    session["draft"]["invariantPoints"] = []
    from pathlib import Path

    from PIL import Image, ImageDraw

    image_path = Path("/app/reports/liquidus-move-stroke.png")
    image_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("L", (700, 500), 255)
    ImageDraw.Draw(canvas).line(pixels, fill=0, width=3)
    canvas.save(image_path)
    session["image"]["path"] = str(image_path)
    return session


def _span_bow(session: dict, span: int) -> float:
    from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
    from source_extract.review.binary_axes import axes_from_digitization

    axes = axes_from_digitization(session["draft"])
    fit = session["draft"]["liquidus"][0]["fits"][span]
    pixels = evaluate_fit(fit, axes)
    start, end = pixels[0], pixels[-1]
    chord = math.hypot(end[0] - start[0], end[1] - start[1]) or 1.0
    worst = 0.0
    for pixel in pixels:
        gap = abs((end[0] - start[0]) * (start[1] - pixel[1]) - (start[0] - pixel[0]) * (end[1] - start[1])) / chord
        worst = max(worst, gap)
    return worst


def _printed_gap(session: dict, span: int) -> float:
    from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
    from source_extract.review.binary_axes import axes_from_digitization
    from source_extract.review.liquidus_stroke_trace import trace_printed_span

    axes = axes_from_digitization(session["draft"])
    points = session["draft"]["liquidus"][0]["points"]
    start = axes.to_pixel(float(points[span][0]), float(points[span][1]))
    end = axes.to_pixel(float(points[span + 1][0]), float(points[span + 1][1]))
    stroke = trace_printed_span(session, start, end)
    worst = 0.0
    for pixel in evaluate_fit(session["draft"]["liquidus"][0]["fits"][span], axes):
        gap = min(((pixel[0] - sample[0]) ** 2 + (pixel[1] - sample[1]) ** 2) ** 0.5 for sample in stroke)
        worst = max(worst, gap)
    return worst
