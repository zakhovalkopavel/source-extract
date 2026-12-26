"""Load and save marker-plot review sessions."""

from __future__ import annotations

import json

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_review_status import FigureReviewStatus


class FigureSessionStore:
    """JSON sessions for one marker-plot edit pass."""

    def save(self, session: dict) -> None:
        folder = FigureReviewPaths.sessions_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = FigureReviewPaths.session_path(str(session["id"]))
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(session, indent=2) + "\n")
        temporary.replace(path)
        self._write_edited(session)

    def load(self, session_id: str) -> dict:
        path = FigureReviewPaths.session_path(session_id)
        if not path.is_file():
            raise FileNotFoundError(session_id)
        return json.loads(path.read_text())

    def find_for_figure(self, figure_id: str) -> dict | None:
        folder = FigureReviewPaths.sessions_dir()
        if not folder.is_dir():
            return None
        newest: dict | None = None
        for path in folder.glob("*.json"):
            session = json.loads(path.read_text())
            if session.get("figureId") != figure_id:
                continue
            if newest is None or str(session.get("updatedAt") or "") >= str(newest.get("updatedAt") or ""):
                newest = session
        return newest

    def public(self, session: dict) -> dict:
        figure_id = str(session["figureId"])
        marks = session.get("marks") or []
        review_status = FigureReviewStatus().of_marks(figure_id, marks)
        store = FigureDatasetStore()
        source_id, _table_id, _figure = store.split_id(figure_id)
        stored = store.table(figure_id) is not None
        return {
            "id": session["id"],
            "figureId": figure_id,
            "ref": session.get("ref"),
            "series": self._series(figure_id, session.get("series") or []),
            "marks": marks,
            "curves": session.get("curves") or [],
            "confirmed": review_status in {"confirmed", "confirmed-edited"},
            "reviewStatus": review_status,
            "datasetStored": stored,
            "datasetPath": store.public_path(source_id) if stored else None,
            "plotBox": session.get("plotBox"),
            "xName": session.get("xName"),
            "yName": session.get("yName"),
            "xTicks": session.get("xTicks") or [],
            "yTicks": session.get("yTicks") or [],
            "logX": bool(session.get("logX")),
            "logY": bool(session.get("logY")),
            "undoDepth": len(session.get("undo") or []),
            "imageUrl": f"/api/v1/figures/{figure_id}/image",
            "confidence": "figure-read" if review_status == "confirmed" else "working-edit",
            "note": self._note(review_status),
        }

    def _note(self, review_status: str) -> str:
        if review_status == "confirmed":
            return "Confirmed figure read. The shared dataset file is stored."
        if review_status == "confirmed-edited":
            return "Confirmed earlier. Current edits are not in the dataset until Confirm."
        if review_status == "edited":
            return "Edited overlay. The dataset is unchanged until Confirm."
        return "Working overlay. The dataset is unchanged until Confirm."

    def _series(self, figure_id: str, series: list[dict]) -> list[dict]:
        config_path = FigureReviewPaths.config_path(figure_id)
        boxes = {}
        if config_path.is_file():
            config = MarkerPlotConfigLoader().load(config_path)
            boxes = {item.series_id: list(item.legend_box) for item in config.series}
        rows = []
        for item in series:
            series_id = str(item.get("id"))
            rows.append(
                {
                    **item,
                    "legendBox": item.get("legendBox") or boxes.get(series_id),
                    "legendUrl": f"/api/v1/figures/{figure_id}/legend/{series_id}",
                }
            )
        return rows

    def _write_edited(self, session: dict) -> None:
        figure_id = str(session["figureId"])
        path = FigureReviewPaths.edited_path(figure_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": figure_id,
            "ref": session.get("ref"),
            "confidence": "working-edit",
            "note": "Working edit. Not a stored figure read.",
            "marks": session.get("marks") or [],
            "curves": session.get("curves") or [],
        }
        path.write_text(json.dumps(payload, indent=2) + "\n")
