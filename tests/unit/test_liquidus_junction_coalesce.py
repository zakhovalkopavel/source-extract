"""Liquidus anchors within one coordinate become one point."""

from __future__ import annotations

from source_extract.review.liquidus_junction_coalesce import coalesce_liquidus_junctions


def test_named_junction_ends_sit_on_the_invariant() -> None:
    session = _session()
    session["draft"]["invariantPoints"] = [
        {
            "id": "mgcl2-eutectic",
            "temperature_C": -3.0,
            "liquid_wt": {"H2O": 69.0, "MgCl2": 31.0},
            "sources": [{"pixel": [410.0, 456.0]}],
        }
    ]
    session["draft"]["liquidus"][0]["to"] = "mgcl2-eutectic"
    session["draft"]["liquidus"][1]["from"] = "mgcl2-eutectic"
    changed = coalesce_liquidus_junctions(session)
    assert changed
    left = session["draft"]["liquidus"][0]["points"][-1]
    right = session["draft"]["liquidus"][1]["points"][0]
    assert left == right
    from source_extract.review.binary_axes import axes_from_digitization

    axes = axes_from_digitization(session["draft"])
    assert axes is not None
    expected = axes.to_data(410.0, 456.0)
    assert left == [round(expected[0], 1), round(expected[1], 1)]


def test_merged_section_with_one_anchor_is_removed() -> None:
    session = _session()
    session["draft"]["liquidus"].append(
        {
            "phase": "solid",
            "from": "j2",
            "to": "j3",
            "points": [[32.2, -4.7]],
            "fits": [],
        }
    )
    session["provenance"] = {"liquidus": {"0": "user", "1": "user", "2": "user"}}
    assert coalesce_liquidus_junctions(session)
    branches = session["draft"]["liquidus"]
    assert len(branches) == 2
    assert all(len(branch["points"]) >= 2 for branch in branches)
    assert all(branch.get("fits") for branch in branches)
    assert session["provenance"]["liquidus"] == {"0": "user", "1": "user"}


def test_near_section_ends_become_one_point() -> None:
    session = _session()
    changed = coalesce_liquidus_junctions(session)
    assert changed
    left = session["draft"]["liquidus"][0]["points"][-1]
    right = session["draft"]["liquidus"][1]["points"][0]
    assert left == right
    assert left == [30.5, -2.9]


def _session() -> dict:
    return {
        "id": "liquidus-junction",
        "systemId": "h2o-mgcl2",
        "draft": {
            "system": "H2O-MgCl2",
            "components": ["H2O", "MgCl2"],
            "digitization": {
                "axes": {
                    "xComponent": "MgCl2",
                    "otherComponent": "H2O",
                    "x": {"values": [0.0, 50.0], "pixels": [100.0, 600.0]},
                    "y": {"values": [200.0, 0.0], "pixels": [50.0, 450.0]},
                    "bottomSlope": 0.0,
                    "leftSlope": 0.0,
                    "refPixel": [100.0, 450.0],
                }
            },
            "invariantPoints": [],
            "liquidus": [
                {
                    "phase": "MgCl2·12H2O",
                    "points": [[21.0, -17.0], [30.5, -2.9]],
                    "fits": [
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 1,
                            "coefficients": [-17.0, 1.4842105263157894],
                            "from": [21.0, -17.0],
                            "to": [30.5, -2.9],
                        }
                    ],
                },
                {
                    "phase": "MgCl2·12H2O",
                    "points": [[30.4, -2.9], [32.2, -4.7]],
                    "fits": [
                        {
                            "kind": "explicit",
                            "variable": "wt",
                            "degree": 1,
                            "coefficients": [-2.9, 0.0],
                            "from": [30.4, -2.9],
                            "to": [32.2, -4.7],
                        }
                    ],
                },
            ],
        },
        "image": {"pageOrigin": [0.0, 0.0]},
    }
