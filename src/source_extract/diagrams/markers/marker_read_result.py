"""source_extract.diagrams.markers.marker_read_result — Working output of one figure run."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from source_extract.diagrams.markers.review_mark import ReviewMark
from source_extract.diagrams.markers.review_status import ReviewStatus


@dataclass(frozen=True)
class MarkerReadResult:
    """Working files and marks. Nothing here is a stored dataset."""

    figure_id: str
    marks: tuple[ReviewMark, ...]
    output_dir: Path
    candidates_path: Path
    overlay_path: Path
    review_sheet_path: Path
    summary_path: Path

    def count(self, status: ReviewStatus) -> int:
        return sum(1 for mark in self.marks if mark.status is status)
