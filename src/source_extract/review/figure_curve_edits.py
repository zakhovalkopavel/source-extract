"""Add, drop, and seed curves on a marker-plot review session."""

from __future__ import annotations

from datetime import datetime, timezone

from source_extract.diagrams.markers.curve_stroke_style import CurveStrokeStyle
from source_extract.review.figure_curve_seeder import FigureCurveSeeder
from source_extract.review.figure_session_history import FigureSessionHistory
from source_extract.review.figure_session_store import FigureSessionStore


class FigureCurveEdits:
    """Persist one curve edit and keep an undo snapshot."""

    def __init__(self) -> None:
        self._store = FigureSessionStore()
        self._history = FigureSessionHistory()
        self._seeder = FigureCurveSeeder()

    def seed(
        self,
        session: dict,
        waypoints: list[list[float]],
        series_id: str | None,
        style: str,
    ) -> dict:
        self._check_style(style)
        self._history.push(session)
        session["curves"] = self._seeder.manual(
            str(session["figureId"]),
            waypoints,
            series_id,
            style,
            list(session.get("curves") or []),
        )
        return self._save(session)

    def auto(self, session: dict) -> dict:
        self._history.push(session)
        kept = [
            curve
            for curve in session.get("curves") or []
            if curve.get("source") != "auto"
        ]
        session["curves"] = self._seeder.auto(
            str(session["figureId"]),
            list(session.get("marks") or []),
            kept,
        )
        return self._save(session)

    def fit_series(self, session: dict, series_ids: list[str]) -> dict:
        known = {str(item["id"]) for item in session.get("series") or []}
        chosen = series_ids or sorted(known)
        unknown = [series_id for series_id in chosen if series_id not in known]
        if unknown:
            raise ValueError(f"unknown series {unknown[0]}")
        self._history.push(session)
        session["curves"] = self._seeder.fit_series(
            str(session["figureId"]),
            list(session.get("marks") or []),
            chosen,
            list(session.get("curves") or []),
        )
        return self._save(session)

    def delete(self, session: dict, curve_id: str) -> dict:
        curves = list(session.get("curves") or [])
        if not any(curve.get("id") == curve_id for curve in curves):
            raise KeyError(curve_id)
        self._history.push(session)
        session["curves"] = [curve for curve in curves if curve.get("id") != curve_id]
        return self._save(session)

    def set_style(self, session: dict, curve_id: str, style: str) -> dict:
        self._check_style(style)
        curve = self._curve(session, curve_id)
        self._history.push(session)
        curve["style"] = style
        return self._save(session)

    def _curve(self, session: dict, curve_id: str) -> dict:
        for curve in session.get("curves") or []:
            if curve.get("id") == curve_id:
                return curve
        raise KeyError(curve_id)

    def _check_style(self, style: str) -> None:
        allowed = {item.value for item in CurveStrokeStyle}
        if style not in allowed:
            raise ValueError(f"unknown curve style {style}")

    def _save(self, session: dict) -> dict:
        session["updatedAt"] = datetime.now(timezone.utc).isoformat()
        self._store.save(session)
        return session
