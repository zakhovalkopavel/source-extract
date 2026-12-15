"""Confirmed dataset snapshot, rollback, and intermediate-history cleanup."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from source_extract.review import review_paths as RP
from source_extract.review.session_persist import _push_undo, save_session
from source_extract.review.session_view import _build_view


def confirmed_system_path(system_id: str) -> Path:
    return RP.dataset_dir() / "systems" / f"{system_id}.json"


def has_confirmed(system_id: str) -> bool:
    if not system_id:
        return False
    path = confirmed_system_path(system_id)
    if path.is_file():
        return True
    needle = system_id.lower()
    systems = RP.dataset_dir() / "systems"
    if not systems.is_dir():
        return False
    return any(item.stem.lower() == needle for item in systems.glob("*.json"))


def load_confirmed_system(system_id: str) -> dict[str, Any]:
    path = confirmed_system_path(system_id)
    if not path.is_file():
        needle = system_id.lower()
        systems = RP.dataset_dir() / "systems"
        match = next((item for item in systems.glob("*.json") if item.stem.lower() == needle), None) if systems.is_dir() else None
        if match is None:
            raise FileNotFoundError(f"No confirmed dataset for {system_id}")
        path = match
    return json.loads(path.read_text(encoding="utf-8"))


def confirmed_readonly_session(working: dict[str, Any]) -> dict[str, Any]:
    """Copy the working session and replace its draft with the confirmed dataset."""
    confirmed = load_confirmed_system(str(working.get("systemId") or ""))
    session = copy.deepcopy(working)
    session["draft"] = confirmed
    session["draftSource"] = "systems"
    session["status"] = "confirmed-view"
    session["undo"] = []
    session["view"] = _build_view(session)
    session["hasConfirmed"] = True
    return session


def rollback_to_confirmed(session: dict[str, Any]) -> dict[str, Any]:
    """Restore the working session to the confirmed dataset; keep Undo of the discarded edits."""
    confirmed = load_confirmed_system(str(session.get("systemId") or ""))
    _push_undo(session)
    session["draft"] = confirmed
    session["draftSource"] = "systems"
    session["status"] = "reviewing"
    session["view"] = _build_view(session)
    save_session(session)
    return session


def clear_intermediate_history(system_id: str) -> dict[str, Any]:
    """Keep the primary config and confirmed dataset; remove drafts, sessions, and undo."""
    if not has_confirmed(system_id):
        raise ValueError(f"Confirm {system_id} before clearing intermediate history")
    removed: list[str] = []
    candidate = RP.work_dir() / "candidates" / f"{system_id}.json"
    if candidate.is_file():
        candidate.unlink()
        removed.append(str(candidate))
    needle = system_id.lower()
    for path in list(RP.sessions_dir().glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (data.get("systemId") or path.stem).lower() != needle:
            continue
        session_id = str(data.get("id") or path.stem)
        for extra in (
            path,
            RP.sessions_dir() / f"{session_id}.base.png",
            RP.sessions_dir() / f"{session_id}.live-overlay.png",
            RP.sessions_dir() / f"readonly-{system_id}.base.png",
        ):
            if extra.is_file():
                extra.unlink()
                removed.append(str(extra))
    return {
        "systemId": system_id,
        "keptConfig": str(RP.dataset_dir() / "configs" / f"{system_id}.config.json"),
        "keptConfirmed": str(confirmed_system_path(system_id)),
        "removed": removed,
    }
