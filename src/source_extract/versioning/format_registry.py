"""Registered dataset format versions and change notes."""

from __future__ import annotations

from source_extract.versioning.format_version import FormatVersion

SYSTEM_JSON_V1 = FormatVersion(format_id="phase-diagram-system", version=1)
NBS_ENTRY_V1 = FormatVersion(format_id="nbs-entry", version=1)

HEAT_TREATMENT_INDEX_V1 = FormatVersion(format_id="heat-treatment-index", version=1)
QUENCH_COOLING_CURVE_V1 = FormatVersion(format_id="quench-cooling-curve", version=1)
QUENCH_HTC_PROFILE_V1 = FormatVersion(format_id="quench-htc-profile", version=1)
QUENCHANT_PROPERTY_V1 = FormatVersion(format_id="quenchant-property", version=1)
CCT_DIAGRAM_V1 = FormatVersion(format_id="cct-diagram", version=1)
SOLUTION_PHASE_EQUILIBRIUM_V1 = FormatVersion(
    format_id="solution-phase-equilibrium", version=1
)
QUENCHANT_MODEL_PARAMETER_V1 = FormatVersion(
    format_id="quenchant-model-parameter", version=1
)
QUENCH_COOLING_TIME_TABLE_V1 = FormatVersion(
    format_id="quench-cooling-time-table", version=1
)

_CHANGE_NOTES: dict[tuple[str, int], str] = {
    (SYSTEM_JSON_V1.format_id, SYSTEM_JSON_V1.version): "Initial system JSON shape (components, invariants, liquidus).",
    (NBS_ENTRY_V1.format_id, NBS_ENTRY_V1.version): "Initial NBS Table I entry shape.",
    (HEAT_TREATMENT_INDEX_V1.format_id, HEAT_TREATMENT_INDEX_V1.version): (
        "Empty catalog of promoted heat-treatment datasets; kinds map to entry paths."
    ),
    (QUENCH_COOLING_CURVE_V1.format_id, QUENCH_COOLING_CURVE_V1.version): (
        "Probe cooling curve T(t) with conditions, calibration error, confidence and ref."
    ),
    (QUENCH_HTC_PROFILE_V1.format_id, QUENCH_HTC_PROFILE_V1.version): (
        "Reconstructed h(T_surface) profile linked to a source cooling curve."
    ),
    (QUENCHANT_PROPERTY_V1.format_id, QUENCHANT_PROPERTY_V1.version): (
        "Single quenchant property point with confidence and basis."
    ),
    (CCT_DIAGRAM_V1.format_id, CCT_DIAGRAM_V1.version): (
        "CCT/TTT diagram: composition, austenitising, phase polylines, hardness labels."
    ),
    (SOLUTION_PHASE_EQUILIBRIUM_V1.format_id, SOLUTION_PHASE_EQUILIBRIUM_V1.version): (
        "Water–salt boiling/ice/hydrate branch series with valid range and model kind."
    ),
    (QUENCHANT_MODEL_PARAMETER_V1.format_id, QUENCHANT_MODEL_PARAMETER_V1.version): (
        "Kobasko/boiling-window parameter series (Ω(Bi), k_F, Ms, q_cr1, HTC vs bath T)."
    ),
    (QUENCH_COOLING_TIME_TABLE_V1.format_id, QUENCH_COOLING_TIME_TABLE_V1.version): (
        "Tabulated cooling times by probe position and target temperature."
    ),
}


class FormatRegistry:
    """Lookup registered formats and change notes."""

    @staticmethod
    def get(format_id: str, version: int) -> FormatVersion:
        key = (format_id, version)
        if key not in _CHANGE_NOTES:
            raise KeyError(f"Unknown format {format_id}@v{version}")
        return FormatVersion(format_id=format_id, version=version)

    @staticmethod
    def change_note(format_id: str, version: int) -> str:
        return _CHANGE_NOTES[(format_id, version)]

    @staticmethod
    def list_formats() -> list[FormatVersion]:
        return [
            SYSTEM_JSON_V1,
            NBS_ENTRY_V1,
            HEAT_TREATMENT_INDEX_V1,
            QUENCH_COOLING_CURVE_V1,
            QUENCH_HTC_PROFILE_V1,
            QUENCHANT_PROPERTY_V1,
            CCT_DIAGRAM_V1,
            SOLUTION_PHASE_EQUILIBRIUM_V1,
            QUENCHANT_MODEL_PARAMETER_V1,
            QUENCH_COOLING_TIME_TABLE_V1,
        ]
