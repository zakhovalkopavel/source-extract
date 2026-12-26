"""source_extract.diagrams.markers.marker_candidate — One template-match peak."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MarkerCandidate:
    """A proposed marker centre before review classification."""

    series_id: str
    x_page: float
    y_page: float
    match_score: float
    ink_fraction: float
    cleaned_ink_ratio: float
    shape_ok: bool
