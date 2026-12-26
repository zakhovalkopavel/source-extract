"""Marker-plot review: list figures, open a session, and serve page images."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse

from source_extract.api.deps.require_admin import require_admin
from source_extract.api.routers.figure_review_schemas import FigureSessionBody
from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_catalog import FigureCatalog
from source_extract.review.figure_dataset_store import FigureDatasetStore
from source_extract.review.figure_curve_isolate import FigureCurveIsolate
from source_extract.review.figure_legend_crop import FigureLegendCrop
from source_extract.review.figure_review_paths import FigureReviewPaths
from source_extract.review.figure_session_factory import FigureSessionFactory
from source_extract.review.figure_session_store import FigureSessionStore

router = APIRouter(tags=["figures"])


@router.get("/figures")
def list_figures() -> dict:
    return {"figures": FigureCatalog().list_figures()}


@router.get("/figures/{figure_id}/dataset")
def figure_dataset(figure_id: str) -> dict:
    try:
        return FigureDatasetStore().read(figure_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/figures/{figure_id}")
def figure_draft(figure_id: str) -> dict:
    try:
        return FigureSessionFactory().draft(figure_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/figures/{figure_id}/image")
def figure_image(figure_id: str) -> FileResponse:
    try:
        path = FigureCalibrator().page_image(figure_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(path)


@router.get("/figures/{figure_id}/legend/{series_id}")
def figure_legend(figure_id: str, series_id: str) -> Response:
    try:
        payload = FigureLegendCrop().png(figure_id, series_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return Response(content=payload, media_type="image/png")


@router.get("/figures/{figure_id}/isolate")
def figure_isolate(figure_id: str) -> FileResponse:
    try:
        marks = FigureCatalog().kept_marks(figure_id)
        FigureCurveIsolate().isolate(figure_id, marks)
        path = FigureReviewPaths.isolate_path(figure_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(path)


@router.post("/figures/sessions", dependencies=[Depends(require_admin)])
def open_figure_session(body: FigureSessionBody) -> dict:
    try:
        session = FigureSessionFactory().open_session(body.figureId, body.forceNew)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FigureSessionStore().public(session)


@router.get("/figures/sessions/{session_id}", dependencies=[Depends(require_admin)])
def get_figure_session(session_id: str) -> dict:
    try:
        session = FigureSessionStore().load(session_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FigureSessionStore().public(session)
