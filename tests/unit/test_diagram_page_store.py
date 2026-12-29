"""Clean diagram pages kept in the dataset open without the working folders."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from source_extract.review.diagram_page_store import DiagramPageStore
from source_extract.review.session_image_synth import _ensure_page_render
from source_extract.review.session_readonly import _readonly_image_meta

NAME = "atlas-p7-400dpi.png"
DRAFT = {
    "components": ["Al2O3", "CaO"],
    "diagramKind": "binary",
    "source": {"ref": "atlas", "pdfPage": 7},
    "digitization": {
        "calibration": "binary",
        "axes": {
            "xComponent": "CaO",
            "otherComponent": "Al2O3",
            "x": {"values": [0, 100], "pixels": [100, 300]},
            "y": {"values": [2300, 1400], "pixels": [100, 300]},
            "bottomSlope": 0.0,
        },
    },
    "liquidus": [],
}


@pytest.fixture
def roots(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    monkeypatch.setenv("SE_WORK_ROOT", str(tmp_path / "work"))
    monkeypatch.setenv("SE_DATASET_ROOT", str(tmp_path / "dataset"))
    return tmp_path / "work", tmp_path / "dataset"


def _page(folder: Path, colour: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (400, 400), colour).save(folder / NAME)
    return folder / NAME


def test_store_copies_the_render_and_keeps_it_without_one(roots: tuple[Path, Path]) -> None:
    work, dataset = roots
    render = _page(work / "renders", "red")
    store = DiagramPageStore(dataset)
    assert store.store(DRAFT, None) is None
    stored = store.store(DRAFT, render)
    assert stored == dataset / "pages" / NAME
    assert stored.read_bytes() == render.read_bytes()
    assert store.store(DRAFT, None) == stored
    assert store.store(DRAFT, stored) == stored


def test_draft_without_a_page_stores_nothing(roots: tuple[Path, Path]) -> None:
    work, dataset = roots
    render = _page(work / "renders", "red")
    assert DiagramPageStore(dataset).store({"source": {"ref": "atlas"}}, render) is None
    assert not dataset.exists()


def test_working_render_wins_over_the_stored_page(roots: tuple[Path, Path]) -> None:
    work, dataset = roots
    stored = _page(dataset / "pages", "blue")
    assert _ensure_page_render(DRAFT) == stored
    render = _page(work / "renders", "red")
    assert _ensure_page_render(DRAFT) == render


def test_guest_view_shows_the_stored_page_without_an_overlay(roots: tuple[Path, Path]) -> None:
    _work, dataset = roots
    _page(dataset / "pages", "blue")
    meta = _readonly_image_meta("al2o3-cao", DRAFT, draft_kind="systems", draft_stem="al2o3-cao")
    assert meta["synthetic"] is False
    assert meta["pageOrigin"] == [40, 40]
    with Image.open(meta["path"]) as picture:
        assert picture.getpixel((5, 5)) == (0, 0, 255)
