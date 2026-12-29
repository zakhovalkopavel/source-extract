"""Keep the page image and axis settings of a confirmed figure beside its dataset."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigurePageStore:
    """Copy one figure page and its config into the dataset ``pages`` folder."""

    def store(self, figure_id: str) -> Path:
        """Copy the working page and config; return the stored page path."""
        figure_id = FigureReviewPaths.safe_id(figure_id)
        config_path = FigureReviewPaths.config_path(figure_id)
        stored_config = FigureReviewPaths.stored_config_path(figure_id)
        if config_path == stored_config:
            return FigureCalibrator().page_image(figure_id)
        raw = json.loads(config_path.read_text())
        name = Path(str(raw["pageImage"])).name
        target = stored_config.parent / name
        try:
            page = FigureCalibrator().working_page_image(figure_id)
        except FileNotFoundError:
            if not target.is_file():
                raise
            page = target
        target.parent.mkdir(parents=True, exist_ok=True)
        if page != target:
            shutil.copyfile(page, target)
        stored_config.write_text(
            json.dumps({**raw, "pageImage": name}, indent=2, ensure_ascii=False) + "\n"
        )
        return target
