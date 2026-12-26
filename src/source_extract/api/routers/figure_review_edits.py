"""Marker and confirm edits for one figure review session."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from source_extract.api.deps.require_admin import require_admin
from source_extract.api.routers.figure_review_schemas import (
    FigureAddBody,
    FigureBatchBody,
    FigureBatchSeriesBody,
    FigureMarkBody,
    FigureMoveBody,
    FigureSeriesBody,
)
from source_extract.api.routers.figure_review_support import FigureReviewSupport
from source_extract.review.figure_confirm import FigureConfirm
from source_extract.review.figure_mark_edits import FigureMarkEdits

router = APIRouter(tags=["figures"], dependencies=[Depends(require_admin)])
_support = FigureReviewSupport()


@router.post("/figures/sessions/{session_id}/marks/move")
def move_figure_mark(session_id: str, body: FigureMoveBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureMarkEdits().move(session, body.markId, body.xPage, body.yPage),
    )


@router.post("/figures/sessions/{session_id}/marks/delete")
def delete_figure_mark(session_id: str, body: FigureMarkBody) -> dict:
    return _support.edit(
        session_id, lambda session: FigureMarkEdits().delete(session, body.markId)
    )


@router.post("/figures/sessions/{session_id}/marks/delete-batch")
def delete_figure_marks(session_id: str, body: FigureBatchBody) -> dict:
    return _support.edit(
        session_id, lambda session: FigureMarkEdits().delete_many(session, body.markIds)
    )


@router.post("/figures/sessions/{session_id}/marks/add")
def add_figure_mark(session_id: str, body: FigureAddBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureMarkEdits().add(session, body.seriesId, body.xPage, body.yPage),
    )


@router.post("/figures/sessions/{session_id}/marks/series")
def set_figure_series(session_id: str, body: FigureSeriesBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureMarkEdits().set_series(session, body.markId, body.seriesId),
    )


@router.post("/figures/sessions/{session_id}/marks/series-batch")
def set_figure_series_batch(session_id: str, body: FigureBatchSeriesBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureMarkEdits().set_series_many(
            session, body.markIds, body.seriesId
        ),
    )


@router.post("/figures/sessions/{session_id}/undo")
def undo_figure_edit(session_id: str) -> dict:
    return _support.edit(session_id, lambda session: FigureMarkEdits().undo(session))


@router.post("/figures/sessions/{session_id}/confirm")
def confirm_figure_session(session_id: str) -> dict:
    return _support.edit(session_id, lambda session: FigureConfirm().confirm(session))
