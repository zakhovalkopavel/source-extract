"""Confirmed dataset view, rollback, and intermediate history cleanup."""

from __future__ import annotations

import json
from pathlib import Path

from source_extract.review.confirmed_history import (
    clear_intermediate_history,
    confirmed_readonly_session,
    has_confirmed,
    rollback_to_confirmed,
)
from source_extract.review.session_factory import find_reusable_session
from source_extract.review.session_readonly import build_readonly_session


def test_open_reads_saved_liquidus_without_refit(tmp_path: Path, monkeypatch) -> None:
    work, dataset = _roots(tmp_path, monkeypatch)
    candidate = {
        "system": "NaCl-H2O",
        "components": ["H2O", "NaCl"],
        "digitization": {
            "axes": {
                "xComponent": "NaCl",
                "otherComponent": "H2O",
                "x": {"values": [0, 30], "pixels": [100, 400]},
                "y": {"values": [100, 0], "pixels": [80, 400]},
                "bottomSlope": 0.0,
                "leftSlope": 0.0,
                "refPixel": [100, 400],
            }
        },
        "invariantPoints": [
            {"id": "nacl-j1", "temperature_C": -20, "liquid_wt": {"H2O": 77.3, "NaCl": 22.7}, "sources": [{"pixel": [320, 360]}]}
        ],
        "liquidus": [
            {
                "phase": "ice",
                "from": "ice melting point",
                "to": "nacl-j1",
                "points": [[0.5, -0.3], [21.8, -19.7]],
                "fits": [
                    {
                        "kind": "explicit",
                        "variable": "wt",
                        "degree": 1,
                        "coefficients": [0.0, -1.0],
                        "from": [0.5, -0.3],
                        "to": [21.8, -19.7],
                    }
                ],
            }
        ],
    }
    (work / "candidates" / "NaCl-H2O.json").write_text(json.dumps(candidate), encoding="utf-8")
    session = build_readonly_session("NaCl-H2O", preferred_source="candidates", adapter_id="aqueous-phase-diagrams")
    assert session["draft"]["liquidus"][0]["points"] == [[0.5, -0.3], [21.8, -19.7]]
    assert session["hasConfirmed"] is False


def test_open_prefers_active_session_over_candidate(tmp_path: Path, monkeypatch) -> None:
    work, _dataset = _roots(tmp_path, monkeypatch)
    (work / "candidates" / "NaCl-H2O.json").write_text(
        json.dumps(_binary_draft([[0.5, -0.3], [21.8, -19.7]])),
        encoding="utf-8",
    )
    session = {
        "id": "sess-1",
        "systemId": "NaCl-H2O",
        "status": "reviewing",
        "draftSource": "candidates",
        "draft": _binary_draft([[0.5, -0.3], [22.8, -20.4]]),
        "updatedAt": "2026-12-15T00:00:00+00:00",
    }
    (work / "review-sessions" / "sess-1.json").write_text(json.dumps(session), encoding="utf-8")
    opened = build_readonly_session("NaCl-H2O", preferred_source="candidates")
    assert opened["draft"]["liquidus"][0]["points"][-1] == [22.8, -20.4]
    assert find_reusable_session("NaCl-H2O")["id"] == "sess-1"


def test_confirmed_view_rollback_and_clear(tmp_path: Path, monkeypatch) -> None:
    work, dataset = _roots(tmp_path, monkeypatch)
    confirmed = _binary_draft([[0.5, -0.3], [22.7, -20.0]])
    working = _binary_draft([[0.5, -0.3], [23.0, -21.0]])
    (dataset / "systems" / "NaCl-H2O.json").write_text(json.dumps(confirmed), encoding="utf-8")
    (dataset / "configs" / "NaCl-H2O.config.json").write_text("{}", encoding="utf-8")
    (work / "candidates" / "NaCl-H2O.json").write_text(json.dumps(working), encoding="utf-8")
    session = {
        "id": "sess-2",
        "systemId": "NaCl-H2O",
        "status": "reviewing",
        "draft": working,
        "undo": [],
        "image": {"path": "", "width": 10, "height": 10, "pageOrigin": [0, 0]},
        "pixelOrigin": [0, 0],
        "nodes": [],
        "provenance": {"points": {}, "boundaries": {}, "isotherms": {}, "liquidus": {}},
    }
    monkeypatch.setattr("source_extract.review.confirmed_history.save_session", lambda _session: None)
    assert has_confirmed("NaCl-H2O") is True
    view = confirmed_readonly_session(session)
    assert view["draft"]["liquidus"][0]["points"][-1] == [22.7, -20.0]
    rolled = rollback_to_confirmed(session)
    assert rolled["draft"]["liquidus"][0]["points"][-1] == [22.7, -20.0]
    assert rolled["undo"]
    cleared = clear_intermediate_history("NaCl-H2O")
    assert not (work / "candidates" / "NaCl-H2O.json").is_file()
    assert (dataset / "systems" / "NaCl-H2O.json").is_file()
    assert (dataset / "configs" / "NaCl-H2O.config.json").is_file()
    assert cleared["keptConfirmed"].endswith("NaCl-H2O.json")


def _roots(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    work = tmp_path / "work"
    dataset = tmp_path / "dataset"
    (work / "candidates").mkdir(parents=True)
    (work / "review-sessions").mkdir(parents=True)
    (dataset / "systems").mkdir(parents=True)
    (dataset / "configs").mkdir(parents=True)
    monkeypatch.setattr("source_extract.review.review_paths.work_dir", lambda: work)
    monkeypatch.setattr("source_extract.review.review_paths.dataset_dir", lambda: dataset)
    monkeypatch.setattr("source_extract.review.review_paths.sessions_dir", lambda: work / "review-sessions")
    monkeypatch.setattr("source_extract.review.session_readonly._find_image_path", lambda *args, **kwargs: None)
    monkeypatch.setattr("source_extract.review.session_readonly._read_curves_pixel_origin", lambda _system: [0.0, 0.0])
    monkeypatch.setattr(
        "source_extract.review.session_readonly._readonly_image_meta",
        lambda *args, **kwargs: {
            "path": "",
            "width": 400,
            "height": 400,
            "pageOrigin": [0, 0],
            "synthetic": True,
        },
    )
    return work, dataset


def _binary_draft(points: list[list[float]]) -> dict:
    return {
        "system": "NaCl-H2O",
        "components": ["H2O", "NaCl"],
        "digitization": {
            "axes": {
                "xComponent": "NaCl",
                "otherComponent": "H2O",
                "x": {"values": [0, 30], "pixels": [100, 400]},
                "y": {"values": [100, 0], "pixels": [80, 400]},
                "bottomSlope": 0.0,
                "leftSlope": 0.0,
                "refPixel": [100, 400],
            }
        },
        "invariantPoints": [],
        "liquidus": [
            {
                "phase": "ice",
                "from": "ice melting point",
                "to": "nacl-j1",
                "points": points,
                "fits": [
                    {
                        "kind": "explicit",
                        "variable": "wt",
                        "degree": 1,
                        "coefficients": [0.0, -1.0],
                        "from": points[0],
                        "to": points[1],
                    }
                ],
            }
        ],
    }
