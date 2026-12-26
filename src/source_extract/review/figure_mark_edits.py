"""Move, add, drop, and relabel marks on a marker-plot review session."""

from __future__ import annotations

from datetime import datetime, timezone

from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_session_history import FigureSessionHistory
from source_extract.review.figure_session_store import FigureSessionStore


class FigureMarkEdits:
    """Apply one overlay edit and keep an undo snapshot."""

    def __init__(self) -> None:
        self._store = FigureSessionStore()
        self._calibrator = FigureCalibrator()
        self._history = FigureSessionHistory()

    def move(self, session: dict, mark_id: str, x_page: float, y_page: float) -> dict:
        mark = self._mark(session, mark_id)
        self._history.push(session)
        mark["xPage"] = float(x_page)
        mark["yPage"] = float(y_page)
        mark.update(self._calibrator.apply(str(session["figureId"]), mark))
        mark["status"] = "edited"
        return self._save(session)

    def delete(self, session: dict, mark_id: str) -> dict:
        return self.delete_many(session, [mark_id])

    def delete_many(self, session: dict, mark_ids: list[str]) -> dict:
        wanted = set(mark_ids)
        for mark_id in wanted:
            self._mark(session, mark_id)
        self._history.push(session)
        session["marks"] = [mark for mark in session["marks"] if mark.get("id") not in wanted]
        return self._save(session)

    def add(self, session: dict, series_id: str, x_page: float, y_page: float) -> dict:
        series_ids = {str(item["id"]) for item in session.get("series") or []}
        if series_id not in series_ids:
            raise ValueError(f"unknown series {series_id}")
        self._history.push(session)
        mark = {
            "id": self._next_id(session),
            "series": series_id,
            "xPage": float(x_page),
            "yPage": float(y_page),
            "status": "edited",
            "reason": "placed on the overlay",
        }
        session["marks"].append(self._calibrator.apply(str(session["figureId"]), mark))
        return self._save(session)

    def set_series(self, session: dict, mark_id: str, series_id: str) -> dict:
        return self.set_series_many(session, [mark_id], series_id)

    def set_series_many(self, session: dict, mark_ids: list[str], series_id: str) -> dict:
        series_ids = {str(item["id"]) for item in session.get("series") or []}
        if series_id not in series_ids:
            raise ValueError(f"unknown series {series_id}")
        for mark_id in mark_ids:
            self._mark(session, mark_id)
        self._history.push(session)
        wanted = set(mark_ids)
        for mark in session["marks"]:
            if mark.get("id") in wanted:
                mark["series"] = series_id
                mark["status"] = "edited"
        return self._save(session)

    def undo(self, session: dict) -> dict:
        self._history.undo(session)
        return self._save(session)

    def _mark(self, session: dict, mark_id: str) -> dict:
        for mark in session.get("marks") or []:
            if mark.get("id") == mark_id:
                return mark
        raise KeyError(mark_id)

    def _next_id(self, session: dict) -> str:
        used = {str(mark.get("id")) for mark in session.get("marks") or []}
        index = 0
        while f"m{index}" in used:
            index += 1
        return f"m{index}"

    def _save(self, session: dict) -> dict:
        session["updatedAt"] = datetime.now(timezone.utc).isoformat()
        self._store.save(session)
        return session
