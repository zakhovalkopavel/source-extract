"""List marker-plot figures that have a detector list or a stored page."""

from __future__ import annotations

import json

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_review_status import FigureReviewStatus


class FigureCatalog:
    """Working figures available for overlay editing."""

    def list_figures(self) -> list[dict]:
        rows: list[dict] = []
        for figure_id in self._figure_ids():
            config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
            marks = self.kept_marks(figure_id)
            review_status = FigureReviewStatus().of_marks(figure_id, marks)
            rows.append(
                {
                    "id": figure_id,
                    "ref": config.ref_key,
                    "markCount": len(marks),
                    "edited": review_status in {"edited", "confirmed-edited"},
                    "confirmed": review_status in {"confirmed", "confirmed-edited"},
                    "reviewStatus": review_status,
                    "datasetStored": FigureDatasetStore().table(figure_id) is not None,
                    "datasetFile": FigureReviewPaths.dataset_path(
                        FigureDatasetStore().split_id(figure_id)[0]
                    ).is_file(),
                    "series": [
                        {
                            "id": series.series_id,
                            "shape": series.shape.value,
                            "legendBox": list(series.legend_box),
                            "legendUrl": f"/api/v1/figures/{figure_id}/legend/{series.series_id}",
                        }
                        for series in config.series
                    ],
                }
            )
        return rows

    def kept_marks(self, figure_id: str) -> list[dict]:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        edited = FigureReviewPaths.edited_path(figure_id)
        source = edited if edited.is_file() else FigureReviewPaths.candidates_path(figure_id)
        if not source.is_file():
            return self._stored_marks(figure_id)
        payload = json.loads(source.read_text())
        marks = payload.get("marks") or []
        if edited.is_file():
            return list(marks)
        return [mark for mark in marks if mark.get("status") != "drop"]

    def _figure_ids(self) -> list[str]:
        suffix = ".config.json"
        working = {
            path.name[: -len(suffix)]
            for path in FigureReviewPaths.pipeline_dir().glob(f"*{suffix}")
        }
        stored = {
            path.name[: -len(suffix)]
            for path in FigureReviewPaths.dataset_root().glob(f"*/pages/*{suffix}")
        }
        listed = {
            figure_id
            for figure_id in working
            if FigureReviewPaths.candidates_path(figure_id).is_file()
        }
        return sorted(listed | stored)

    def _stored_marks(self, figure_id: str) -> list[dict]:
        table = FigureDatasetStore().table(figure_id)
        if table is None:
            raise FileNotFoundError(figure_id)
        return [
            {"series": str(series["id"]), "xPage": point["xPage"], "yPage": point["yPage"]}
            for series in table.get("series") or []
            for point in series.get("points") or []
        ]
