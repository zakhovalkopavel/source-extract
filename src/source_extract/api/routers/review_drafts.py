"""Public read-only draft load (no review-sessions disk writes)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

from source_extract.review import review_paths as RP
from source_extract.review.binary_axes import axes_from_digitization, is_binary_draft
from source_extract.review.session_image_refresh import _attach_reference_overlay
from source_extract.review.session_image_synth import _triangle_page_bbox
from source_extract.review.session_readonly import build_readonly_session, public_readonly_draft

router = APIRouter(tags=["review"])


def _load_readonly(system_id: str, draft_source: str | None, adapter_id: str | None) -> dict[str, Any]:
    with RP.using_adapter(adapter_id):
        try:
            return build_readonly_session(
                system_id,
                preferred_source=draft_source,
                adapter_id=adapter_id,
            )
        except FileNotFoundError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc


@router.get("/drafts/{system_id}")
def get_readonly_draft(
    system_id: str,
    draftSource: str | None = Query(default=None),
    adapterId: str | None = Query(default=None),
) -> dict[str, Any]:
    return public_readonly_draft(_load_readonly(system_id, draftSource, adapterId))


@router.get("/drafts/{system_id}/confirmed")
def get_confirmed_draft(
    system_id: str,
    draftSource: str | None = Query(default=None),
    adapterId: str | None = Query(default=None),
) -> dict[str, Any]:
    from source_extract.review.confirmed_history import confirmed_readonly_session

    try:
        return public_readonly_draft(
            confirmed_readonly_session(_load_readonly(system_id, draftSource, adapterId))
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/drafts/{system_id}/image")
def readonly_draft_image(
    system_id: str,
    draftSource: str | None = Query(default=None),
    adapterId: str | None = Query(default=None),
) -> Response:
    session = _load_readonly(system_id, draftSource, adapterId)
    path = session["image"].get("path") or ""
    if path and Path(path).is_file():
        return FileResponse(path, media_type="image/png")
    draft = session.get("draft") or {}
    if is_binary_draft(draft):
        axes = axes_from_digitization(draft)
        if axes is None:
            img = Image.new("RGB", (800, 600), (240, 240, 240))
            origin = list(session["image"].get("pageOrigin") or [0, 0])
        else:
            x0, y0, x1, y1 = axes.page_bbox(margin=60.0)
            w = max(1, x1 - x0)
            h = max(1, y1 - y0)
            img = Image.new("RGB", (w, h), (240, 240, 240))
            origin = [x0, y0]
    else:
        x0, y0, x1, y1, corners, _components = _triangle_page_bbox(draft)
        w = max(1, x1 - x0)
        h = max(1, y1 - y0)
        img = Image.new("RGB", (w, h), (245, 245, 245))
        draw = ImageDraw.Draw(img)
        pts = [(c[0] - x0, c[1] - y0) for c in corners]
        draw.polygon(pts, outline=(30, 30, 30), width=2)
        origin = [x0, y0]
    info = PngInfo()
    info.add_text("pageOrigin", f"{int(origin[0])},{int(origin[1])}")
    buf = BytesIO()
    img.save(buf, format="PNG", pnginfo=info)
    return Response(buf.getvalue(), media_type="image/png")


@router.get("/drafts/{system_id}/reference-overlay.png")
def readonly_reference_overlay(
    system_id: str,
    draftSource: str | None = Query(default=None),
    adapterId: str | None = Query(default=None),
) -> FileResponse:
    session = _attach_reference_overlay(_load_readonly(system_id, draftSource, adapterId))
    path = session["image"].get("referenceOverlayPath")
    if not path or not Path(path).is_file():
        raise HTTPException(404, "No reference overlay PNG for this system")
    return FileResponse(path, media_type="image/png")
