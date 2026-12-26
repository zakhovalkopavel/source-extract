"""Confirm writes the shared figure-read file; edits alone leave it unchanged."""

from __future__ import annotations

import json
from pathlib import Path

from source_extract.review.figure_catalog import FigureCatalog
from source_extract.review.figure_confirm import FigureConfirm
from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_mark_edits import FigureMarkEdits
from source_extract.review.figure_session_factory import FigureSessionFactory


def _write_figure(root: Path) -> None:
    pipeline = root / "figure-pipeline"
    figure = pipeline / "sample-source-fig1"
    figure.mkdir(parents=True)
    page = pipeline / "sample-source-fig1-page.png"
    page.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
        b"\x00\x00\x00\x03\x00\x01\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    config = {
        "id": "sample-source-fig1",
        "ref": "sample-source",
        "pageImage": str(page),
        "plotBox": [0, 0, 100, 100],
        "series": [{"id": "1", "shape": "open_circle", "legendBox": [1, 1, 8, 8]}],
        "xTicks": [[10, 1.0], [90, 10.0]],
        "yTicks": [[10, 1.0], [90, 10.0]],
        "xName": "heatFlux_W_m2",
        "yName": "alpha_W_m2K",
        "logX": False,
        "logY": False,
    }
    (pipeline / "sample-source-fig1.config.json").write_text(json.dumps(config))
    candidates = {
        "id": "sample-source-fig1",
        "marks": [{"series": "1", "xPage": 50.0, "yPage": 50.0, "status": "review"}],
    }
    (figure / "candidates.json").write_text(json.dumps(candidates))


def test_edit_without_confirm_does_not_create_the_dataset(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("SE_FIGURE_DATASET_ROOT", str(tmp_path / "shared"))
    _write_figure(tmp_path)
    session = FigureSessionFactory().open_session("sample-source-fig1")
    FigureMarkEdits().move(session, session["marks"][0]["id"], 90.0, 90.0)
    assert not (tmp_path / "shared" / "sample-source" / "figure-reads.json").exists()
    row = FigureCatalog().list_figures()[0]
    assert row["reviewStatus"] == "edited"


def test_confirm_creates_then_updates_the_dataset(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("SE_FIGURE_DATASET_ROOT", str(tmp_path / "shared"))
    _write_figure(tmp_path)
    session = FigureSessionFactory().open_session("sample-source-fig1")
    FigureConfirm().confirm(session)
    path = tmp_path / "shared" / "sample-source" / "figure-reads.json"
    first = json.loads(path.read_text())
    assert first["confidence"] == "figure-read"
    assert first["tables"][0]["id"] == "fig1"
    assert first["tables"][0]["series"][0]["points"][0]["xPage"] == 50.0
    assert FigureCatalog().list_figures()[0]["reviewStatus"] == "confirmed"
    moved = FigureMarkEdits().move(session, session["marks"][0]["id"], 90.0, 90.0)
    unchanged = json.loads(path.read_text())
    assert unchanged["tables"][0]["series"][0]["points"][0]["xPage"] == 50.0
    assert FigureCatalog().list_figures()[0]["reviewStatus"] == "confirmed-edited"
    FigureConfirm().confirm(moved)
    updated = json.loads(path.read_text())
    assert updated["tables"][0]["series"][0]["points"][0]["xPage"] == 90.0
    view = FigureDatasetStore().read("sample-source-fig1")
    assert view["stored"] is True
    assert "figure-reads.json" in view["path"]
    assert '"fig1"' in view["content"]
