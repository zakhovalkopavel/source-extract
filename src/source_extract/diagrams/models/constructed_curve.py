"""
source_extract.diagrams.models.constructed_curve — Anchors and fitted spans of one binary curve.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ConstructedCurve:
    """Critical anchors, one fit per span, and the pixels used to draw the fit.

    ``points`` are ``[wt% x-component, °C]``. Intermediate stroke pixels are not stored.
    """

    points: list[list[float]]
    fits: list[dict]
    display_pixels: list[tuple[float, float]] = field(default_factory=list)
    anchor_pixels: list[tuple[float, float]] = field(default_factory=list)
    max_deviation_px: float = 0.0
    manual: bool = False
