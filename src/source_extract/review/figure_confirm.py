"""Confirm a working overlay and write the shared figure-read dataset."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_page_store import FigurePageStore
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_session_store import FigureSessionStore


class FigureConfirm:
    """Accept the overlay and store the current graphic as a figure read."""

    def confirm(self, session: dict) -> dict:
        figure_id = FigureReviewPaths.safe_id(str(session["figureId"]))
        FigurePageStore().store(figure_id)
        path = FigureReviewPaths.confirmed_path(figure_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": figure_id,
            "ref": session.get("ref"),
            "confidence": "figure-read",
            "note": "Confirmed overlay stored in figure-reads.json.",
            "marks": session.get("marks") or [],
            "curves": session.get("curves") or [],
        }
        path.write_text(json.dumps(payload, indent=2) + "\n")
        dataset = FigureDatasetStore().write(session)
        session["confirmedAt"] = datetime.now(timezone.utc).isoformat()
        session["datasetPath"] = str(dataset)
        FigureSessionStore().save(session)
        return session
