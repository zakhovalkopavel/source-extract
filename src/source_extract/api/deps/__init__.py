"""FastAPI dependencies for the source-extract API."""

from __future__ import annotations

from source_extract.api.deps.require_admin import require_admin

__all__ = ["require_admin"]
