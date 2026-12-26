"""Marker-plot review edits move, drop, and restore overlay marks."""

from __future__ import annotations

import json
from pathlib import Path

from source_extract.review.figure_mark_edits import FigureMarkEdits
from source_extract.review.figure_session_factory import FigureSessionFactory


def _write_figure(root: Path) -> None:
    pipeline = root / "figure-pipeline"
    figure = pipeline / "sample-fig"
    figure.mkdir(parents=True)
    page = pipeline / "sample-fig-page.png"
    page.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x00\x03\x00\x01\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    config = {
        "id": "sample-fig",
        "ref": "sample-source",
        "pageImage": str(page),
        "plotBox": [0, 0, 100, 100],
        "series": [{"id": "1", "shape": "open_circle", "legendBox": [1, 1, 8, 8]}],
        "xTicks": [[10, 1.0], [90, 10.0]],
        "yTicks": [[10, 1.0], [90, 10.0]],
        "xName": "x",
        "yName": "y",
        "logX": False,
        "logY": False,
    }
    (pipeline / "sample-fig.config.json").write_text(json.dumps(config))
    candidates = {
        "id": "sample-fig",
        "marks": [
            {"series": "1", "xPage": 50.0, "yPage": 50.0, "status": "review"},
            {"series": "1", "xPage": 20.0, "yPage": 20.0, "status": "drop"},
        ],
    }
    (figure / "candidates.json").write_text(json.dumps(candidates))


def test_figure_edit_moves_a_mark_and_undo_restores_it(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(tmp_path))
    _write_figure(tmp_path)
    session = FigureSessionFactory().open_session("sample-fig")
    assert len(session["marks"]) == 1
    mark_id = session["marks"][0]["id"]
    moved = FigureMarkEdits().move(session, mark_id, 90.0, 90.0)
    assert moved["marks"][0]["xPage"] == 90.0
    assert moved["marks"][0]["xValue"] == 10.0
    restored = FigureMarkEdits().undo(moved)
    assert restored["marks"][0]["xPage"] == 50.0
    FigureMarkEdits().delete(restored, mark_id)
    assert restored["marks"] == []
