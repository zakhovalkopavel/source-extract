"""
source_extract.diagrams.tracing.average_line_filter — Remove peaks from the average centre line.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT


def filter_average_line(pixels: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Drop isolated peaks on the average centre line and keep the ends."""
    if len(pixels) < 3:
        return [tuple(map(float, point)) for point in pixels]
    repaired = _pull_peaks(pixels)
    return _median(repaired, int(CURVE_FIT["peakFilterRadius"]))


def _pull_peaks(pixels: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = np.asarray(pixels, float).copy()
    reach = int(CURVE_FIT["spikeReach"])
    limit = float(CURVE_FIT["tolerancePx"])
    if len(pts) <= 2 * reach:
        return [tuple(map(float, point)) for point in pts]
    for _ in range(2):
        nxt = pts.copy()
        for i in range(reach, len(pts) - reach):
            a, b = pts[i - reach], pts[i + reach]
            span = b - a
            length = float(span @ span)
            if length < 1e-9:
                continue
            t = float(np.clip(((pts[i] - a) @ span) / length, 0.0, 1.0))
            foot = a + t * span
            if float(np.linalg.norm(pts[i] - foot)) > limit:
                nxt[i] = foot
        pts = nxt
    return [tuple(map(float, point)) for point in pts]


def _median(pixels: list[tuple[float, float]], radius: int) -> list[tuple[float, float]]:
    pts = np.asarray(pixels, float)
    if radius <= 0 or len(pts) < 3:
        return [tuple(map(float, point)) for point in pts]
    out = pts.copy()
    for i in range(1, len(pts) - 1):
        left = max(0, i - radius)
        right = min(len(pts), i + radius + 1)
        out[i] = np.median(pts[left:right], axis=0)
    out[0] = pts[0]
    out[-1] = pts[-1]
    return [tuple(map(float, point)) for point in out]
