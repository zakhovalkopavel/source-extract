"""Build a read-only review payload without writing review-sessions to disk."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from source_extract.review.binary_axes import axes_from_digitization, is_binary_draft
from source_extract.review.draft_resolver import _resolve_draft_path
from source_extract.review.export import isotherms_missing_temperature
from source_extract.review.nodes_attach import (
    _attach_nodes,
    _ensure_page_calibration,
    _read_curves_pixel_origin,
    merge_detected_isotherms,
)
from source_extract.review.session_common import _as_wt_list, _default_arrows, _now
from source_extract.review import review_paths as RP
from source_extract.review.session_image import _find_image_path
from source_extract.review.session_image_refresh import _attach_reference_overlay
from source_extract.review.session_image_synth import (
    _binary_frame_image,
    _clean_scan_crop,
    _ensure_page_render,
    _read_image_meta,
    _source_is_diagram_crop,
    _ternary_frame_image,
    _triangle_page_bbox,
)
from source_extract.review.session_view import _build_view


def _binary_axes_origin(draft: dict[str, Any], *, margin: float = 60.0) -> list[int] | None:
    """Page-space top-left of the binary axes crop (matches admin ``_binary_frame_image``)."""
    axes = axes_from_digitization(draft)
    if axes is None:
        return None
    x0, y0, _x1, _y1 = axes.page_bbox(margin=margin)
    return [int(x0), int(y0)]


def _readonly_image_meta(
    system_id: str,
    draft: dict[str, Any],
    *,
    draft_kind: str,
    draft_stem: str,
) -> dict[str, Any]:
    """Resolve scan/overlay meta without copying into sessions_dir.

    Binary extract overlays often omit PNG ``pageOrigin`` (defaults to ``[0,0]``).
    Liquidus view pixels are absolute page coords minus origin — a zero origin
    shifts curves down/right. Prefer the axes crop origin when the PNG is missing it.
    """
    binary = is_binary_draft(draft)
    axes_origin = _binary_axes_origin(draft) if binary else None
    png = _find_image_path(system_id, draft_stem, draft_kind=draft_kind)
    if png is not None:
        meta = _read_image_meta(png)
        origin = list(meta.get("pageOrigin") or [0, 0])
        if axes_origin is not None and origin == [0, 0] and not _source_is_diagram_crop(
            draft, meta
        ):
            meta["pageOrigin"] = list(axes_origin)
            origin = list(meta["pageOrigin"])
        # Prefer a clean atlas crop (no baked curves) as the canvas background.
        dest = RP.sessions_dir() / f"readonly-{draft_stem}.base.png"
        clean = _clean_scan_crop(
            draft,
            page_origin=(int(origin[0]), int(origin[1])),
            width=int(meta["width"]),
            height=int(meta["height"]),
            dest=dest,
        )
        if clean is not None:
            clean["draftSource"] = draft_kind
            return clean
        meta["draftSource"] = draft_kind
        return meta
    if (axes_origin is not None or not binary) and _ensure_page_render(draft) is not None:
        dest = RP.sessions_dir() / f"readonly-{draft_stem}.base.png"
        frame = _binary_frame_image if binary else _ternary_frame_image
        return {**frame(draft, dest), "draftSource": draft_kind}
    if axes_origin is not None:
        axes = axes_from_digitization(draft)
        assert axes is not None
        x0, y0, x1, y1 = axes.page_bbox(margin=60.0)
        return {
            "path": "",
            "width": max(1, x1 - x0),
            "height": max(1, y1 - y0),
            "pageOrigin": [x0, y0],
            "synthetic": True,
            "draftSource": draft_kind,
        }
    x0, y0, x1, y1, _corners, _components = _triangle_page_bbox(draft)
    return {
        "path": "",
        "width": max(1, x1 - x0),
        "height": max(1, y1 - y0),
        "pageOrigin": [x0, y0],
        "synthetic": True,
        "draftSource": draft_kind,
    }


def build_readonly_session(
    system_id: str,
    preferred_source: str | None = None,
    *,
    adapter_id: str | None = None,
) -> dict[str, Any]:
    """In-memory reviewing session shaped like create_session, never saved."""
    from source_extract.review.session_factory import find_reusable_session

    working = find_reusable_session(system_id, preferred_source=preferred_source)
    if working is not None:
        draft_kind = str(working.get("draftSource") or preferred_source or "candidates")
        draft_path = Path(str(working.get("systemId") or system_id))
        draft = copy.deepcopy(working["draft"])
    else:
        draft_kind, draft_path = _resolve_draft_path(system_id, preferred=preferred_source)
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
    draft.setdefault("invariantPoints", [])
    draft.setdefault("phases", draft.get("phases") or [])
    binary = is_binary_draft(draft)
    if binary:
        draft.setdefault("liquidus", [])
        dig = draft.setdefault("digitization", {})
        if "calibration" not in dig:
            dig["calibration"] = ""
        axes = axes_from_digitization(draft)
        if axes is not None and not isinstance(dig.get("axes"), dict):
            dig["axes"] = axes.to_dict()
    else:
        draft.setdefault("boundaryCurves", [])
        draft.setdefault("isotherms", [])
        if "digitization" not in draft or "calibration" not in draft.get("digitization", {}):
            raise ValueError(
                f"Draft {draft_path} has no digitization.calibration — cannot open in review UI"
            )

    pixel_origin = _read_curves_pixel_origin(system_id)
    if not binary:
        _ensure_page_calibration(draft, pixel_origin)
        merge_detected_isotherms(draft, system_id, pixel_origin)

    components = list(draft.get("components") or [])
    if not binary:
        for bc in draft.get("boundaryCurves", []):
            bc["polyline_wt"] = _as_wt_list(bc.get("polyline_wt") or [], components)
            if "arrows" not in bc:
                path = list(bc.get("path") or [])
                bc["arrows"] = _default_arrows(path) or (
                    ["?"] if len(bc.get("polyline_wt") or []) >= 2 else []
                )
        for iso in draft.get("isotherms", []):
            iso["polyline_wt"] = _as_wt_list(iso.get("polyline_wt") or [], components)

    image = _readonly_image_meta(
        system_id,
        draft,
        draft_kind=draft_kind,
        draft_stem=draft_path.stem,
    )
    session_id = f"readonly-{draft_path.stem}"
    session: dict[str, Any] = {
        "id": session_id,
        "systemId": draft_path.stem,
        "system": draft.get("system", system_id),
        "adapterId": adapter_id or "phase-diagrams",
        "draftSource": draft_kind,
        "diagramKind": "binary" if binary else "ternary",
        "pixelOrigin": list(pixel_origin),
        "createdAt": _now(),
        "updatedAt": _now(),
        "status": "reviewing",
        "image": image,
        "draft": draft,
        "undo": [],
        "provenance": {"points": {}, "boundaries": {}, "isotherms": {}, "liquidus": {}},
        "guidance": {"cards": [], "answers": []},
        "persistence": "guest",
    }
    if not binary:
        _attach_nodes(session, force=True)
        from source_extract.review.temperature_labels import assign_isotherm_temps_from_labels

        assign_isotherm_temps_from_labels(session)
    else:
        session["nodes"] = []
    session["view"] = _build_view(session)
    from source_extract.review.confirmed_history import has_confirmed

    session["hasConfirmed"] = has_confirmed(str(session.get("systemId") or system_id))
    return session


def _draft_query(session: dict[str, Any]) -> str:
    """Query string so guest image/draft URLs hit the correct adapter roots."""
    params: list[str] = []
    adapter_id = session.get("adapterId")
    if adapter_id:
        params.append(f"adapterId={adapter_id}")
    draft_source = session.get("draftSource")
    if draft_source:
        params.append(f"draftSource={draft_source}")
    return f"?{'&'.join(params)}" if params else ""


def public_readonly_draft(session: dict[str, Any]) -> dict[str, Any]:
    """Public session JSON with draft image URLs (no review-sessions paths)."""
    session = _attach_reference_overlay(copy.deepcopy(session))
    system_id = session["systemId"]
    draft_source = session.get("draftSource")
    adapter_id = session.get("adapterId") or "phase-diagrams"
    source_q = _draft_query(session)
    has_ref = bool(session["image"].get("hasReferenceOverlay"))
    missing_iso_t = isotherms_missing_temperature(session)
    diagram_kind = session.get("diagramKind") or (
        "binary" if is_binary_draft(session.get("draft")) else "ternary"
    )
    return {
        "id": session["id"],
        "systemId": system_id,
        "system": session["system"],
        "adapterId": adapter_id,
        "draftSource": draft_source,
        "diagramKind": diagram_kind,
        "pixelOrigin": session.get("pixelOrigin"),
        "status": session["status"],
        "createdAt": session["createdAt"],
        "updatedAt": session["updatedAt"],
        "persistence": "guest",
        "image": {
            "width": session["image"]["width"],
            "height": session["image"]["height"],
            "pageOrigin": session["image"]["pageOrigin"],
            "synthetic": bool(session["image"].get("synthetic")),
            "cleanScan": bool(session["image"].get("cleanScan")),
            "hasReferenceOverlay": has_ref,
            "url": f"/api/v1/review/drafts/{system_id}/image{source_q}",
            "liveOverlayUrl": None,
            "referenceOverlayUrl": (
                f"/api/v1/review/drafts/{system_id}/reference-overlay.png{source_q}"
                if has_ref
                else None
            ),
            "referencePageOrigin": session["image"].get("referencePageOrigin"),
            "referenceSize": session["image"].get("referenceSize"),
            "hasLiveOverlay": False,
        },
        "components": session["draft"]["components"],
        "phases": session["draft"].get("phases", []),
        "source": session["draft"].get("source"),
        "view": _build_view(session),
        "nodeCount": len(session.get("nodes") or []),
        "guidance": session.get("guidance", {"cards": [], "answers": []}),
        "undoDepth": 0,
        "provenance": session.get("provenance"),
        "validation": {
            "canConfirm": False,
            "missingIsothermTemperatures": missing_iso_t,
        },
        "hasConfirmed": bool(session.get("hasConfirmed")),
    }
