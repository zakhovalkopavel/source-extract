"""Working marker-plot reader on a synthetic plot."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.diagrams.markers.marker_plot_reader import MarkerPlotReader
from source_extract.diagrams.markers.review_status import ReviewStatus

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marker_synthetic_figure import write_synthetic_page


def test_reader_finds_synthetic_markers_and_skips_the_legend(tmp_path: Path) -> None:
    page = tmp_path / "page.png"
    raw = write_synthetic_page(page)
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(raw))
    config = MarkerPlotConfigLoader().load(config_path)
    out = tmp_path / "work"
    result = MarkerPlotReader().run(config, out)
    kept = [
        mark
        for mark in result.marks
        if mark.status in (ReviewStatus.AUTO_KEEP, ReviewStatus.REVIEW)
    ]
    series = {mark.series_id for mark in kept}
    assert "1" in series
    assert "2" in series
    assert "3" in series
    plus = min(
        (mark for mark in kept if mark.series_id == "1"),
        key=lambda mark: abs(mark.x_page - 56) + abs(mark.y_page - 140),
    )
    assert abs(plus.x_page - 56) < 4
    assert abs(plus.y_page - 140) < 4
    assert all(mark.x_page < 200 for mark in kept)
    payload = json.loads((out / "candidates.json").read_text())
    assert payload["confidence"] == "working-detector"
    assert (out / "overlay.png").is_file()
    assert (out / "review-sheet.png").is_file()
