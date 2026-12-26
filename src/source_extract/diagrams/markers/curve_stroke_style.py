"""Printed stroke style of one figure curve."""

from __future__ import annotations

from enum import Enum


class CurveStrokeStyle(str, Enum):
    """Legend stroke of a printed curve."""

    SOLID = "solid"
    DASHED = "dashed"
    DOTTED = "dotted"
    DASH_DOT = "dash_dot"
    UNKNOWN = "unknown"
