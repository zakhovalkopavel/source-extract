"""source_extract.diagrams.markers.marker_shape — Drawn marker shapes used as legend templates."""

from __future__ import annotations

from enum import Enum


class MarkerShape(str, Enum):
    """Legend shape of one experimental series."""

    PLUS = "plus"
    OPEN_CIRCLE = "open_circle"
    FILLED_CIRCLE = "filled_circle"
    OPEN_SQUARE = "open_square"
    FILLED_SQUARE = "filled_square"
    OPEN_TRIANGLE = "open_triangle"
    FILLED_TRIANGLE = "filled_triangle"
    OPEN_INVERTED_TRIANGLE = "open_inverted_triangle"
    FILLED_INVERTED_TRIANGLE = "filled_inverted_triangle"
    OTHER = "other"
