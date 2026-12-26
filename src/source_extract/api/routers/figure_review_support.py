"""Shared session edit wrapper for figure review routers."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import HTTPException

from source_extract.review.figure_session_store import FigureSessionStore


class FigureReviewSupport:
    """Load a session, apply one edit, and return the public view."""

    def edit(self, session_id: str, apply: Callable[[dict], dict]) -> dict:
        store = FigureSessionStore()
        try:
            session = store.load(session_id)
            return store.public(apply(session))
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (KeyError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
