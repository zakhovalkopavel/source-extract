"""List marker-plot working figures that have a detector list."""

from __future__ import annotations

import json

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_review_status import FigureReviewStatus


class FigureCatalog:
    """Working figures available for overlay editing."""

    def list_figures(self) -> list[dict]:
        pipeline = FigureReviewPaths.pipeline_dir()
        if not pipeline.is_dir():
            return []
        rows: list[dict] = []
        for config_path in sorted(pipeline.glob("*.config.json")):
            figure_id = FigureReviewPaths.safe_id(config_path.name[: -len(".config.json")])
            candidates = FigureReviewPaths.candidates_path(figure_id)
            if not candidates.is_file():
                continue
            config = MarkerPlotConfigLoader().load(config_path)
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
        payload = json.loads(source.read_text())
        marks = payload.get("marks") or []
        if edited.is_file():
            return list(marks)
        return [mark for mark in marks if mark.get("status") != "drop"]
