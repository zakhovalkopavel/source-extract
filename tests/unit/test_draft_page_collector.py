"""Pages of drafts are stored as well as pages of confirmed systems."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from source_extract.adapters.adapter_roots import AdapterRoots
from source_extract.review import draft_page_collector
from source_extract.review.draft_page_collector import DraftPageCollector


def _draft(folder: Path, name: str, page: int) -> str:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    path.write_text(json.dumps({"source": {"ref": "atlas", "pdfPage": page}}))
    return str(path)


def test_collects_drafts_plates_and_reports_missing(tmp_path: Path, monkeypatch) -> None:
    work, dataset = tmp_path / "work", tmp_path / "dataset"
    (work / "renders").mkdir(parents=True)
    for page in (1, 2, 3):
        Image.new("RGB", (9, 9)).save(work / "renders" / f"atlas-p{page}-400dpi.png")
    rows = [
        {"draftPath": _draft(dataset / "systems", "confirmed", 1)},
        {
            "draftPath": _draft(work / "candidates", "draft", 2),
            "plates": [{"draftPath": _draft(work / "candidates", "draft-plate", 3)}],
        },
        {"draftPath": _draft(work / "candidates", "no-scan", 4)},
    ]
    roots = AdapterRoots(current=dataset, history=tmp_path / "history", work=work)
    adapter = SimpleNamespace(roots=lambda: roots, list_systems=lambda: rows)
    registry = SimpleNamespace(get=lambda _name: adapter)
    monkeypatch.setattr(draft_page_collector, "get_registry", lambda: registry)
    monkeypatch.setattr("source_extract.adapters.adapter_registry.get_registry", lambda: registry)

    assert DraftPageCollector().collect("any") == (4, 3, ["no-scan"])
    assert len(list((dataset / "pages").glob("*.png"))) == 3
