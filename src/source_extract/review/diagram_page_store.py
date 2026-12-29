"""Keep the clean page scan of a phase diagram beside its dataset."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


class DiagramPageStore:
    """Page rasters in the dataset ``pages`` folder, named like the render cache."""

    def __init__(self, dataset_root: Path) -> None:
        self._pages = dataset_root / "pages"

    @staticmethod
    def file_name(draft: dict[str, Any]) -> str | None:
        """Raster file name for the page the draft cites, or None without a page."""
        source = draft.get("source") or {}
        ref = source.get("ref")
        page = source.get("pdfPage")
        if not ref or page is None:
            return None
        return f"{ref}-p{int(page)}-400dpi.png"

    def page(self, draft: dict[str, Any]) -> Path | None:
        """Return the stored page of the draft when it exists."""
        name = self.file_name(draft)
        path = self._pages / name if name else None
        return path if path is not None and path.is_file() else None

    def store(self, draft: dict[str, Any], render: Path | None) -> Path | None:
        """Copy the page render into the dataset; without a render keep what is stored."""
        name = self.file_name(draft)
        if name is None or render is None or not render.is_file():
            return self.page(draft)
        target = self._pages / name
        if render != target:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(render, target)
        return target
