"""Open a marker-plot review session from the working detector list."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_catalog import FigureCatalog
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_session_store import FigureSessionStore


class FigureSessionFactory:
    """Build a public draft or a saved edit session for one figure."""

    def __init__(self) -> None:
        self._store = FigureSessionStore()
        self._catalog = FigureCatalog()
        self._calibrator = FigureCalibrator()

    def draft(self, figure_id: str) -> dict:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        session = self._store.find_for_figure(figure_id)
        if session is None:
            session = self._fresh(figure_id)
            session["id"] = f"draft-{figure_id}"
        return self._store.public(session)

    def open_session(self, figure_id: str, force_new: bool = False) -> dict:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        if not force_new:
            existing = self._store.find_for_figure(figure_id)
            if existing is not None:
                return existing
        session = self._fresh(figure_id)
        self._store.save(session)
        return session

    def _fresh(self, figure_id: str) -> dict:
        config_path = FigureReviewPaths.config_path(figure_id)
        if not config_path.is_file():
            raise FileNotFoundError(figure_id)
        config = MarkerPlotConfigLoader().load(config_path)
        self._calibrator.page_image(figure_id)
        marks = []
        for index, mark in enumerate(self._catalog.kept_marks(figure_id)):
            item = dict(mark)
            item["id"] = str(mark.get("id") or f"m{index}")
            marks.append(item)
        return {
            "id": uuid.uuid4().hex,
            "figureId": figure_id,
            "ref": config.ref_key,
            "series": [
                {
                    "id": series.series_id,
                    "shape": series.shape.value,
                    "legendBox": list(series.legend_box),
                    "legendUrl": f"/api/v1/figures/{figure_id}/legend/{series.series_id}",
                }
                for series in config.series
            ],
            "marks": marks,
            "curves": [],
            "plotBox": list(config.plot_box),
            "xName": config.x_name,
            "yName": config.y_name,
            "xTicks": [[tick.pixel, tick.value] for tick in config.x_ticks],
            "yTicks": [[tick.pixel, tick.value] for tick in config.y_ticks],
            "logX": config.log_x,
            "logY": config.log_y,
            "undo": [],
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }
