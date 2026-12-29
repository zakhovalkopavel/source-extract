"""Store the clean page scan of every diagram the review screens list."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from source_extract.adapters.adapter_registry import get_registry
from source_extract.review import review_paths as RP
from source_extract.review.diagram_page_store import DiagramPageStore
from source_extract.review.session_image_synth import _ensure_page_render


class DraftPageCollector:
    """Copy page scans of drafts and confirmed systems into the dataset."""

    def collect(self, adapter_id: str) -> tuple[int, int, list[str]]:
        """Return the listed drafts, the stored pages, and drafts without a page."""
        with RP.using_adapter(adapter_id):
            store = DiagramPageStore(RP.dataset_dir())
            drafts = self._draft_paths(get_registry().get(adapter_id).list_systems())
            pages: set[Path] = set()
            missing: list[str] = []
            for path in drafts:
                draft = json.loads(path.read_text(encoding="utf-8"))
                page = store.store(draft, _ensure_page_render(draft))
                if page is None:
                    missing.append(path.stem)
                else:
                    pages.add(page)
            return len(drafts), len(pages), missing

    @staticmethod
    def _draft_paths(rows: list[dict[str, Any]]) -> list[Path]:
        entries = [entry for row in rows for entry in (row, *(row.get("plates") or []))]
        return sorted({Path(str(entry["draftPath"])) for entry in entries if entry.get("draftPath")})


if __name__ == "__main__":
    for name in sys.argv[1:]:
        listed, stored, without = DraftPageCollector().collect(name)
        print(f"{name}: {listed} diagrams listed, {stored} page images stored")
        if without:
            print(f"  no page image: {', '.join(without)}")
