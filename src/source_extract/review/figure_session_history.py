"""Undo snapshots for one marker-plot review session."""

from __future__ import annotations

import copy

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS


class FigureSessionHistory:
    """Keep mark and curve snapshots for undo."""

    def push(self, session: dict) -> None:
        undo = list(session.get("undo") or [])
        undo.append(
            {
                "marks": copy.deepcopy(session.get("marks") or []),
                "curves": copy.deepcopy(session.get("curves") or []),
            }
        )
        limit = int(FIGURE_REVIEW_LIMITS["undo_limit"])
        session["undo"] = undo[-limit:]

    def undo(self, session: dict) -> dict:
        undo = list(session.get("undo") or [])
        if not undo:
            raise ValueError("Nothing to undo")
        snapshot = undo.pop()
        if isinstance(snapshot, list):
            session["marks"] = snapshot
        else:
            session["marks"] = snapshot.get("marks") or []
            session["curves"] = snapshot.get("curves") or []
        session["undo"] = undo
        return session
