"""
source_extract.diagrams.markers.marker_plot_reader — Run detection, scoring, and working overlays.

The output is a working list. A point is stored only after its mark sits on
the drawn marker of the stated series on the page image.

Refs
----
  MarkerPlotConfig.ref_key names the work that prints the page.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.legend_template import LegendTemplate
from source_extract.diagrams.markers.marker_detector import MarkerDetector
from source_extract.diagrams.markers.marker_scorer import MarkerScorer
from source_extract.diagrams.markers.overlay_writer import OverlayWriter
from source_extract.diagrams.markers.marker_read_result import MarkerReadResult
from source_extract.diagrams.markers.review_sheet_writer import ReviewSheetWriter
from source_extract.diagrams.markers.review_status import ReviewStatus


class MarkerPlotReader:
    """Detect, score, and write working files for one marker plot."""

    def __init__(self) -> None:
        self._detector = MarkerDetector()
        self._scorer = MarkerScorer()
        self._overlay = OverlayWriter()
        self._sheet = ReviewSheetWriter()

    def run(self, config: MarkerPlotConfig, output_dir: Path) -> MarkerReadResult:
        page = Image.open(config.page_image)
        gray = np.array(page.convert("L"))
        legend_ink = {
            series.series_id: LegendTemplate(series, gray).ink_fraction
            for series in config.series
        }
        candidates = self._detector.detect(gray, config)
        marks = self._scorer.score(candidates, config, legend_ink)
        output_dir.mkdir(parents=True, exist_ok=True)
        candidates_path = output_dir / "candidates.json"
        overlay_path = output_dir / "overlay.png"
        review_sheet_path = output_dir / "review-sheet.png"
        summary_path = output_dir / "summary.json"
        payload = {
            "id": config.figure_id,
            "ref": config.ref_key,
            "confidence": "working-detector",
            "note": (
                "Working detector list. Not a stored figure read. "
                "A point is stored only after overlay acceptance."
            ),
            "marks": [mark.to_dict() for mark in marks],
        }
        candidates_path.write_text(json.dumps(payload, indent=2) + "\n")
        self._overlay.write(page, config, marks, overlay_path)
        self._sheet.write(page, marks, review_sheet_path)
        summary = {
            "id": config.figure_id,
            "autoKeep": sum(1 for mark in marks if mark.status is ReviewStatus.AUTO_KEEP),
            "review": sum(1 for mark in marks if mark.status is ReviewStatus.REVIEW),
            "drop": sum(1 for mark in marks if mark.status is ReviewStatus.DROP),
            "total": len(marks),
        }
        summary_path.write_text(json.dumps(summary, indent=2) + "\n")
        return MarkerReadResult(
            figure_id=config.figure_id,
            marks=tuple(marks),
            output_dir=output_dir,
            candidates_path=candidates_path,
            overlay_path=overlay_path,
            review_sheet_path=review_sheet_path,
            summary_path=summary_path,
        )
