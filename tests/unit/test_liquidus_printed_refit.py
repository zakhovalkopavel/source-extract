"""A span that left the printed stroke is fitted again from that stroke."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from source_extract.diagrams.tracing.curve_segment_fitter import evaluate_fit
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_move_refit import refit_offstroke_liquidus


def test_offstroke_span_is_refit_on_the_printed_stroke() -> None:
    session = _stroke_session()
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    before = evaluate_fit(session["draft"]["liquidus"][0]["fits"][0], axes)
    assert _gap(before, session["_stroke"]) > 6.0
    changed = refit_offstroke_liquidus(session)
    assert changed
    fitted = evaluate_fit(session["draft"]["liquidus"][0]["fits"][0], axes)
    assert _gap(fitted, session["_stroke"]) <= 5.0


def test_offstroke_span_keeps_the_stored_fit_when_the_trace_is_farther() -> None:
    session = _stroke_session()
    blank = Path("/app/reports/liquidus-printed-refit-blank.png")
    Image.new("L", (700, 500), 255).save(blank)
    session["image"]["path"] = str(blank)
    stored = session["draft"]["liquidus"][0]["fits"][0]
    changed = refit_offstroke_liquidus(session)
    assert not changed
    assert session["draft"]["liquidus"][0]["fits"][0] == stored


def _stroke_session() -> dict:
    session = {
        "id": "printed-refit",
        "systemId": "NaCl-H2O",
        "draft": {
            "system": "NaCl-H2O",
            "components": ["H2O", "NaCl"],
            "digitization": {
                "axes": {
                    "xComponent": "NaCl",
                    "otherComponent": "H2O",
                    "x": {"values": [0.0, 50.0], "pixels": [100.0, 600.0]},
                    "y": {"values": [200.0, 0.0], "pixels": [50.0, 450.0]},
                    "bottomSlope": 0.0,
                    "leftSlope": 0.0,
                    "refPixel": [100.0, 450.0],
                }
            },
            "liquidus": [
                {
                    "phase": "solid",
                    "points": [[20.0, 55.0], [40.0, 135.0]],
                    "fits": [
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 1,
                            "coefficients": [-25.0, 4.0],
                            "from": [20.0, 55.0],
                            "to": [40.0, 135.0],
                        }
                    ],
                }
            ],
        },
        "image": {"pageOrigin": [0.0, 0.0]},
    }
    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    stroke = []
    for step in range(41):
        wt = 20.0 + step * 0.5
        temp = 40.0 + 4.0 * (wt - 20.0) + 0.15 * (wt - 30.0) ** 2
        stroke.append(axes.to_pixel(wt, temp))
    image_path = Path("/app/reports/liquidus-printed-refit.png")
    image_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("L", (700, 500), 255)
    ImageDraw.Draw(canvas).line(stroke, fill=0, width=3)
    canvas.save(image_path)
    session["image"]["path"] = str(image_path)
    session["_stroke"] = stroke
    return session


def _gap(fitted, stroke) -> float:
    worst = 0.0
    for pixel in fitted:
        gap = min(((pixel[0] - sample[0]) ** 2 + (pixel[1] - sample[1]) ** 2) ** 0.5 for sample in stroke)
        worst = max(worst, gap)
    return worst
