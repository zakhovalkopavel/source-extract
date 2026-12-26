"""Review sheet writes one crop per doubtful mark."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from source_extract.diagrams.markers.review_mark import ReviewMark
from source_extract.diagrams.markers.review_sheet_writer import ReviewSheetWriter
from source_extract.diagrams.markers.review_status import ReviewStatus


def test_review_sheet_writes_a_crop_for_a_review_mark(tmp_path: Path) -> None:
    page = Image.new("RGB", (80, 80), (255, 255, 255))
    mark = ReviewMark(
        series_id="1",
        x_page=40.0,
        y_page=40.0,
        x_value=1.0,
        y_value=10.0,
        x_uncertainty=0.1,
        y_uncertainty=1.0,
        match_score=0.55,
        series_gap=0.1,
        isolation_px=20.0,
        status=ReviewStatus.REVIEW,
        reason="match is usable but below the auto-keep score",
    )
    path = tmp_path / "review-sheet.png"
    ReviewSheetWriter().write(page, [mark], path)
    assert path.is_file()
    sheet = Image.open(path)
    assert sheet.size[0] > 0
    assert sheet.size[1] > 0
