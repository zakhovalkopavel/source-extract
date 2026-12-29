"""Confirm keeps the page image and config beside the dataset."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_catalog import FigureCatalog
from source_extract.review.figure_confirm import FigureConfirm
from source_extract.review.figure_legend_crop import FigureLegendCrop
from source_extract.review.figure_session_factory import FigureSessionFactory

FIGURE_ID = "sample-source-fig1"


@pytest.fixture
def roots(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    work = tmp_path / "work"
    pages = tmp_path / "shared" / "sample-source" / "pages"
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(work))
    monkeypatch.setenv("SE_FIGURE_DATASET_ROOT", str(tmp_path / "shared"))
    figure = work / "figure-pipeline" / FIGURE_ID
    figure.mkdir(parents=True)
    page = work / "page-p7-300dpi.png"
    Image.new("RGB", (100, 100), "white").save(page)
    config = {
        "id": FIGURE_ID,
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
    (figure.parent / f"{FIGURE_ID}.config.json").write_text(json.dumps(config))
    marks = [{"series": "1", "xPage": 50.0, "yPage": 50.0, "status": "review"}]
    (figure / "candidates.json").write_text(json.dumps({"id": FIGURE_ID, "marks": marks}))
    return work, pages


def test_open_without_confirm_stores_no_page(roots: tuple[Path, Path]) -> None:
    work, pages = roots
    FigureSessionFactory().open_session(FIGURE_ID)
    assert not pages.exists()
    assert FigureCalibrator().page_image(FIGURE_ID) == work / "page-p7-300dpi.png"


def test_confirm_copies_the_page_and_config(roots: tuple[Path, Path]) -> None:
    work, pages = roots
    FigureConfirm().confirm(FigureSessionFactory().open_session(FIGURE_ID))
    stored = pages / "page-p7-300dpi.png"
    assert stored.read_bytes() == (work / "page-p7-300dpi.png").read_bytes()
    config = json.loads((pages / f"{FIGURE_ID}.config.json").read_text())
    assert config["pageImage"] == "page-p7-300dpi.png"
    assert FigureCalibrator().page_image(FIGURE_ID) == stored


def test_later_confirm_refreshes_the_stored_page(roots: tuple[Path, Path]) -> None:
    work, pages = roots
    session = FigureSessionFactory().open_session(FIGURE_ID)
    FigureConfirm().confirm(session)
    Image.new("RGB", (100, 100), "red").save(work / "page-p7-300dpi.png")
    FigureConfirm().confirm(session)
    stored = pages / "page-p7-300dpi.png"
    assert stored.read_bytes() == (work / "page-p7-300dpi.png").read_bytes()


def test_figure_opens_and_confirms_without_working_files(roots: tuple[Path, Path]) -> None:
    work, pages = roots
    FigureConfirm().confirm(FigureSessionFactory().open_session(FIGURE_ID))
    shutil.rmtree(work)
    row = FigureCatalog().list_figures()[0]
    assert (row["id"], row["markCount"], row["reviewStatus"]) == (FIGURE_ID, 1, "confirmed")
    assert FigureLegendCrop().png(FIGURE_ID, "1").startswith(b"\x89PNG")
    session = FigureSessionFactory().open_session(FIGURE_ID)
    assert session["marks"][0]["xPage"] == 50.0
    FigureConfirm().confirm(session)
    assert (pages / "page-p7-300dpi.png").is_file()


def test_missing_page_blocks_confirm(roots: tuple[Path, Path]) -> None:
    work, pages = roots
    session = FigureSessionFactory().open_session(FIGURE_ID)
    (work / "page-p7-300dpi.png").unlink()
    with pytest.raises(FileNotFoundError):
        FigureConfirm().confirm(session)
    assert not (pages.parent / "figure-reads.json").exists()
