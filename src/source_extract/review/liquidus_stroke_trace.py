"""Trace a water-salt span on the printed scan."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.detection.ink_mask import ink_mask
from source_extract.diagrams.tracing.curve_tracer import trace_path


def scan_mask(session: dict[str, Any]) -> tuple[np.ndarray | None, tuple[float, float]]:
    """Ink mask of the review scan, with the page origin."""
    return _scan_mask(session)


def trace_printed_span(
    session: dict[str, Any],
    start_page: Sequence[float],
    end_page: Sequence[float],
) -> list[tuple[float, float]]:
    """Page pixels of the printed stroke from ``start_page`` to ``end_page``."""
    mask, origin = _scan_mask(session)
    if mask is None:
        return []
    start = _to_image(start_page, origin)
    end = _to_image(end_page, origin)
    traced = trace_path(mask, start, end)
    return [(pixel[0] + origin[0], pixel[1] + origin[1]) for pixel in traced.pixels]


def snap_printed_pixel(session: dict[str, Any], image_pixel: Sequence[float]) -> list[float]:
    """Move a click onto the printed stroke when that stroke is within the trace snap."""
    mask, _origin = _scan_mask(session)
    if mask is None:
        return [float(image_pixel[0]), float(image_pixel[1])]
    x = float(image_pixel[0])
    y = float(image_pixel[1])
    limit = float(CURVE_FIT["traceSnapPx"])
    radius = int(math.ceil(limit))
    x0 = max(0, int(round(x)) - radius)
    y0 = max(0, int(round(y)) - radius)
    x1 = min(mask.shape[1], int(round(x)) + radius + 1)
    y1 = min(mask.shape[0], int(round(y)) + radius + 1)
    rows, cols = np.where(mask[y0:y1, x0:x1])
    if len(cols) == 0:
        return [x, y]
    dx = cols + x0 - x
    dy = rows + y0 - y
    dist = np.hypot(dx, dy)
    nearest = int(dist.argmin())
    if float(dist[nearest]) > limit:
        return [x, y]
    return [float(cols[nearest] + x0), float(rows[nearest] + y0)]


def _scan_mask(session: dict[str, Any]) -> tuple[np.ndarray | None, tuple[float, float]]:
    image = session.get("image") or {}
    path = image.get("path")
    origin_raw = image.get("pageOrigin") or [0.0, 0.0]
    origin = (float(origin_raw[0]), float(origin_raw[1]))
    if not path or not Path(path).is_file():
        return None, origin
    grey = np.asarray(Image.open(path).convert("L"))
    return ink_mask(grey), origin


def _to_image(page: Sequence[float], origin: tuple[float, float]) -> tuple[float, float]:
    return float(page[0]) - origin[0], float(page[1]) - origin[1]
