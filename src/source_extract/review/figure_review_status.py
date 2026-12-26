"""Confirm and edit state of one working marker plot."""

from __future__ import annotations

from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigureReviewStatus:
    """Label a figure as confirmed, edited, or confirmed and then edited."""

    def of_marks(self, figure_id: str, marks: list[dict]) -> str:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        store = FigureDatasetStore()
        stored = store.table(figure_id) is not None
        if stored and store.matches(figure_id, marks):
            return "confirmed"
        if stored:
            return "confirmed-edited"
        if FigureReviewPaths.edited_path(figure_id).is_file():
            return "edited"
        return "open"
