"""Confirm writes the reviewed water-salt dataset, including curve fits."""

from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path

from source_extract.review.export import build_confirmed_system, confirm_session


def test_confirmed_binary_keeps_liquidus_fits() -> None:
    confirmed = build_confirmed_system(_binary_session())
    branch = confirmed["liquidus"][0]
    assert branch["points"] == [[0.6, 10.3], [21.0, -17.0]]
    assert branch["fits"][0]["kind"] == "explicit"
    assert branch["fits"][0]["coefficients"] == [10.5, -0.46]
    assert "pixels" not in branch
    assert confirmed["curveModel"].startswith("H2O-salt")
    assert confirmed["solidRanges"][0]["solid"] == "ice"
    assert confirmed["invariantPoints"][0]["notes"] == "Ice + hydrate."


def test_confirmed_plot_temperature_keeps_one_decimal() -> None:
    session = _binary_session()
    session["draft"]["invariantPoints"][0]["temperature_C"] = 8.142776039304607
    session["draft"]["liquidus"][0]["points"][1] = [21.0, -17.686800542842096]
    confirmed = build_confirmed_system(session)
    assert confirmed["invariantPoints"][0]["temperature_C"] == 8.1
    assert confirmed["liquidus"][0]["points"][1] == [21.0, -17.7]


def test_confirm_writes_dataset_with_fits(tmp_path: Path, monkeypatch) -> None:
    dataset = tmp_path / "dataset"
    work = tmp_path / "work"
    image = tmp_path / "base.png"
    image.write_bytes(b"png")
    monkeypatch.setattr("source_extract.review.export.RP.using_adapter", lambda _adapter: nullcontext())
    monkeypatch.setattr("source_extract.review.export.RP.ensure_dirs", lambda: None)
    monkeypatch.setattr("source_extract.review.export.RP.confirmed_dir", lambda: work / "confirmed")
    monkeypatch.setattr("source_extract.review.export.RP.dataset_dir", lambda: dataset)
    monkeypatch.setattr("source_extract.review.export.RP.work_dir", lambda: work)
    monkeypatch.setattr(
        "source_extract.review.export.render_confirmed_overlay",
        lambda _session, path: Path(path).write_bytes(b"overlay"),
    )
    monkeypatch.setattr("source_extract.review.session_persist.save_session", lambda _session: None)

    session = _binary_session()
    session["image"] = {"path": str(image)}
    result = confirm_session(session)

    dataset_path = dataset / "systems" / "h2o-mgcl2.json"
    written = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert result["datasetJson"] == str(dataset_path)
    assert result["summary"]["n_liquidus"] == 1
    assert result["summary"]["n_fits"] == 1
    assert written["liquidus"][0]["fits"][0]["coefficients"] == [10.5, -0.46]
    candidate = json.loads((work / "candidates" / "h2o-mgcl2.json").read_text(encoding="utf-8"))
    assert candidate["liquidus"][0]["fits"] == written["liquidus"][0]["fits"]
    assert session["status"] == "reviewing"
    assert session.get("confirmedAt")


def test_confirm_drops_a_merged_section_with_no_span(tmp_path: Path, monkeypatch) -> None:
    dataset = tmp_path / "dataset"
    work = tmp_path / "work"
    image = tmp_path / "base.png"
    image.write_bytes(b"png")
    monkeypatch.setattr("source_extract.review.export.RP.using_adapter", lambda _adapter: nullcontext())
    monkeypatch.setattr("source_extract.review.export.RP.ensure_dirs", lambda: None)
    monkeypatch.setattr("source_extract.review.export.RP.confirmed_dir", lambda: work / "confirmed")
    monkeypatch.setattr("source_extract.review.export.RP.dataset_dir", lambda: dataset)
    monkeypatch.setattr("source_extract.review.export.RP.work_dir", lambda: work)
    monkeypatch.setattr(
        "source_extract.review.export.render_confirmed_overlay",
        lambda _session, path: Path(path).write_bytes(b"overlay"),
    )
    monkeypatch.setattr("source_extract.review.session_persist.save_session", lambda _session: None)

    session = _binary_session()
    session["image"] = {"path": str(image)}
    session["draft"]["liquidus"].append(
        {
            "phase": "solid",
            "from": "nano2-j2",
            "to": "nano2-j3",
            "points": [[41.9, -4.9]],
            "fits": [],
        }
    )
    result = confirm_session(session)
    written = json.loads((dataset / "systems" / "h2o-mgcl2.json").read_text(encoding="utf-8"))
    assert result["summary"]["n_liquidus"] == 1
    assert written["liquidus"][0]["fits"]
    assert all(len(branch["points"]) >= 2 for branch in written["liquidus"])


def test_confirm_refuses_liquidus_without_fits(monkeypatch) -> None:
    monkeypatch.setattr("source_extract.review.export.RP.using_adapter", lambda _adapter: nullcontext())
    session = _binary_session()
    session["draft"]["liquidus"][0]["fits"] = []
    try:
        confirm_session(session)
    except ValueError as exc:
        assert "no curve fits" in str(exc)
    else:
        raise AssertionError("confirm must refuse a branch with no fits")


def _binary_session() -> dict:
    return {
        "id": "confirm-binary",
        "systemId": "h2o-mgcl2",
        "adapterId": "aqueous-phase-diagrams",
        "draft": {
            "system": "H2O-MgCl2",
            "components": ["H2O", "MgCl2"],
            "units": {"temperature_C": "°C", "liquid_wt": "wt%", "liquidus": "[wt% MgCl2, °C]"},
            "source": {"ref": "russian-solubility-mgcl2-png"},
            "digitization": {"axes": {"xComponent": "MgCl2"}, "method": "reviewed"},
            "phases": ["ice", "boiling"],
            "invariantPoints": [
                {
                    "id": "mgcl2-eutectic",
                    "temperature_C": -33.6,
                    "liquid_wt": {"H2O": 79.4, "MgCl2": 20.6},
                    "notes": "Ice + hydrate.",
                    "sources": [{"pixel": [994, 1757]}],
                }
            ],
            "liquidus": [
                {
                    "phase": "ice",
                    "from": "ice melting point",
                    "to": "mgcl2-eutectic",
                    "status": "extracted",
                    "points": [[0.6, 10.3], [21.0, -17.0]],
                    "fits": [
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 1,
                            "coefficients": [10.5, -0.46],
                            "from": [0.6, 10.3],
                            "to": [21.0, -17.0],
                        }
                    ],
                    "construction": "stroke",
                    "pixels": [[10, 20], [30, 40]],
                }
            ],
            "curveModel": "H2O-salt: seed freezing (SLE) + boiling (VLE).",
            "solidRanges": [{"solid": "ice", "from_wt_MgCl2": 0, "to_wt_MgCl2": 20.6}],
            "boilingRange": {"from_wt_MgCl2": 0, "to_wt_MgCl2": 55.8},
            "liquidusSource": {"ref": "russian-solubility-mgcl2-png"},
            "notes": "Reviewed freezing and boiling curves.",
        },
    }
