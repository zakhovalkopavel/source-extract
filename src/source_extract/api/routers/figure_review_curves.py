"""Curve seed, auto-detect, and series-fit endpoints for figure review."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from source_extract.api.deps.require_admin import require_admin
from source_extract.api.routers.figure_review_schemas import (
    FigureAutoBody,
    FigureCurveBody,
    FigureCurveStyleBody,
    FigureFitBody,
    FigureFitPreviewBody,
    FigureSeedBody,
)
from source_extract.api.routers.figure_review_support import FigureReviewSupport
from source_extract.review.figure_curve_edits import FigureCurveEdits
from source_extract.review.figure_curve_seeder import FigureCurveSeeder

router = APIRouter(tags=["figures"])
_support = FigureReviewSupport()


@router.post("/figures/{figure_id}/curves/auto")
def preview_auto_curves(figure_id: str, body: FigureAutoBody) -> dict:
    try:
        curves = FigureCurveSeeder().auto(figure_id, body.marks, [])
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"curves": curves}


@router.post("/figures/{figure_id}/curves/fit")
def preview_fit_curves(figure_id: str, body: FigureFitPreviewBody) -> dict:
    try:
        curves = FigureCurveSeeder().fit_series(
            figure_id, body.marks, body.seriesIds, []
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"curves": curves}


@router.post(
    "/figures/sessions/{session_id}/curves/seed",
    dependencies=[Depends(require_admin)],
)
def seed_figure_curve(session_id: str, body: FigureSeedBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureCurveEdits().seed(
            session, body.waypoints, body.seriesId, body.style
        ),
    )


@router.post(
    "/figures/sessions/{session_id}/curves/auto",
    dependencies=[Depends(require_admin)],
)
def auto_figure_curves(session_id: str) -> dict:
    return _support.edit(session_id, lambda session: FigureCurveEdits().auto(session))


@router.post(
    "/figures/sessions/{session_id}/curves/fit",
    dependencies=[Depends(require_admin)],
)
def fit_figure_series(session_id: str, body: FigureFitBody) -> dict:
    return _support.edit(
        session_id, lambda session: FigureCurveEdits().fit_series(session, body.seriesIds)
    )


@router.post(
    "/figures/sessions/{session_id}/curves/delete",
    dependencies=[Depends(require_admin)],
)
def delete_figure_curve(session_id: str, body: FigureCurveBody) -> dict:
    return _support.edit(
        session_id, lambda session: FigureCurveEdits().delete(session, body.curveId)
    )


@router.post(
    "/figures/sessions/{session_id}/curves/style",
    dependencies=[Depends(require_admin)],
)
def set_figure_curve_style(session_id: str, body: FigureCurveStyleBody) -> dict:
    return _support.edit(
        session_id,
        lambda session: FigureCurveEdits().set_style(session, body.curveId, body.style),
    )
