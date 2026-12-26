"""Figure review confirm, series fit, and automatic curve seed."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from source_extract.review.figure_confirm import FigureConfirm
from source_extract.review.figure_curve_edits import FigureCurveEdits
from source_extract.review.figure_curve_seeder import FigureCurveSeeder
from source_extract.review.figure_legend_crop import FigureLegendCrop
from source_extract.review.figure_session_factory import FigureSessionFactory


def _write_figure(root: Path) -> None:
    pipeline = root / "figure-pipeline"
    figure = pipeline / "sample-fig"
    figure.mkdir(parents=True)
    page = pipeline / "sample-fig-page.png"
    rgb = np.full((120, 160, 3), 255, dtype=np.uint8)
    rgb[10:110, 80] = 0
    for x in range(20, 141):
        if 78 <= x <= 82:
            continue
        y = int(30 + 0.25 * x)
        rgb[y, x] = 0
        rgb[y + 1, x] = 0
    rgb[18:28, 18:28] = 0
    Image.fromarray(rgb).save(page)
    config = {
        "id": "sample-fig",
        "ref": "sample-source",
        "pageImage": str(page),
        "plotBox": [10, 10, 150, 110],
        "series": [{"id": "1", "shape": "open_circle", "legendBox": [18, 18, 28, 28]}],
        "xTicks": [[20, 1.0], [140, 10.0]],
        "yTicks": [[20, 10.0], [100, 1.0]],
        "xName": "x",
        "yName": "y",
        "logX": False,
        "logY": False,
    }
    (pipeline / "sample-fig.config.json").write_text(json.dumps(config))
    candidates = {
        "id": "sample-fig",
        "marks": [
            {"series": "1", "xPage": 40.0, "yPage": 90.0, "status": "review"},
            {"series": "1", "xPage": 70.0, "yPage": 88.0, "status": "review"},
        ],
    }
    (figure / "candidates.json").write_text(json.dumps(candidates))


def test_confirm_writes_a_working_confirmed_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("SE_FIGURE_DATASET_ROOT", str(tmp_path / "shared"))
    _write_figure(tmp_path)
    session = FigureSessionFactory().open_session("sample-fig")
    FigureConfirm().confirm(session)
    confirmed = tmp_path / "figure-pipeline" / "sample-fig" / "confirmed.json"
    payload = json.loads(confirmed.read_text())
    assert payload["confidence"] == "figure-read"
    assert payload["marks"]
    stored = tmp_path / "shared" / "sample-fig" / "figure-reads.json"
    assert stored.is_file()


def test_series_fit_and_auto_curve_keep_a_grid_gap_closed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SE_FIGURE_WORK_ROOT", str(tmp_path))
    _write_figure(tmp_path)
    session = FigureSessionFactory().open_session("sample-fig")
    fitted = FigureCurveEdits().fit_series(session, ["1"])
    assert fitted["curves"]
    assert fitted["curves"][0]["source"] == "series-fit"
    auto = FigureCurveSeeder().auto("sample-fig", session["marks"], [])
    assert auto
    xs = [point["xPage"] for point in auto[0]["points"]]
    assert min(xs) < 78
    assert max(xs) > 82
    crop = FigureLegendCrop().png("sample-fig", "1")
    assert crop[:8] == b"\x89PNG\r\n\x1a\n"
