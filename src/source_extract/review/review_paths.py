"""Filesystem roots for review sessions (adapter / env — no host brand strings)."""

from __future__ import annotations

import os
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Iterator

from source_extract.adapters.adapter_roots import AdapterRoots
from source_extract.constants.env_names import SE_DATASET_ROOT, SE_HISTORY_ROOT, SE_WORK_ROOT

_active_roots: ContextVar[AdapterRoots | None] = ContextVar("se_review_adapter_roots", default=None)


@contextmanager
def using_adapter(adapter_id: str | None) -> Iterator[None]:
    """Bind review paths to an adapter's roots for the current request/job."""
    if not adapter_id:
        token = _active_roots.set(None)
        try:
            yield
        finally:
            _active_roots.reset(token)
        return
    from source_extract.adapters.adapter_registry import get_registry

    roots = get_registry().get(adapter_id).roots()
    token = _active_roots.set(roots)
    try:
        yield
    finally:
        _active_roots.reset(token)


def work_dir() -> Path:
    active = _active_roots.get()
    if active is not None:
        return active.work
    return Path(os.environ.get(SE_WORK_ROOT, "reports/phase-diagrams"))


def dataset_dir() -> Path:
    active = _active_roots.get()
    if active is not None:
        return active.current
    return Path(os.environ.get(SE_DATASET_ROOT, "shared/processed/phase-diagrams"))


def history_dir() -> Path:
    active = _active_roots.get()
    if active is not None:
        return active.history
    return Path(os.environ.get(SE_HISTORY_ROOT, "reports/phase-diagrams/history"))


def data_dir() -> Path:
    """Writable review-local data under the work root."""
    return work_dir() / "review-data"


def sessions_dir() -> Path:
    return work_dir() / "review-sessions"


def confirmed_dir() -> Path:
    return data_dir() / "confirmed"


def auto_full_dir() -> Path:
    return work_dir() / "auto-full"


def repo_root() -> Path:
    """Best-effort repo root (optional; used only for page PDF renders)."""
    env = os.environ.get("SE_REPO_ROOT")
    if env:
        return Path(env)
    # vendor/source-extract/src/source_extract/review → up to repo
    return Path(__file__).resolve().parents[5]


def draft_search_roots() -> list[tuple[str, Path]]:
    """Ordered (kind, path) pairs for draft JSON discovery."""
    return [
        ("auto-full", auto_full_dir()),
        ("candidates", work_dir() / "candidates"),
        ("systems", dataset_dir() / "systems"),
        ("starts", work_dir() / "starts"),
        ("review-starts", data_dir() / "starts"),
    ]


def ensure_dirs() -> None:
    sessions_dir().mkdir(parents=True, exist_ok=True)
    confirmed_dir().mkdir(parents=True, exist_ok=True)
    (data_dir() / "jobs").mkdir(parents=True, exist_ok=True)
    (data_dir() / "starts").mkdir(parents=True, exist_ok=True)
