"""
source_extract.diagrams.tracing.curve_point_extract — Curve pixels between the trace marks.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.tracing.average_line_filter import filter_average_line
from source_extract.diagrams.tracing.curve_tracer import trace_path


def extract_curve_points(
    mask: np.ndarray,
    pixels: list[tuple[float, float]],
    marks: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Keep the stroke points that belong to the curve.

    A mark-to-mark run that walks backward is a detour onto another stroke.
    That run is traced again inside a corridor around the marks. The centre
    is then smoothed so raster jitter is not treated as curve shape.
    """
    if len(pixels) < 2:
        return list(pixels)
    cleaned = _replace_detours(mask, pixels, marks)
    filtered = filter_average_line(cleaned)
    return _smooth(filtered, int(CURVE_FIT["fitSmoothRadius"]))


def _replace_detours(mask, pixels, marks) -> list[tuple[float, float]]:
    if len(marks) < 2:
        return list(pixels)
    pts = np.asarray(pixels, float)
    indices = [int(np.argmin(np.linalg.norm(pts - np.asarray(mark, float), axis=1))) for mark in marks]
    out = [tuple(map(float, pixels[0]))]
    half = float(CURVE_FIT["corridorPx"])
    for left, right, start, end in zip(indices, indices[1:], marks, marks[1:]):
        piece = pixels[left:right + 1] if right > left else [tuple(start), tuple(end)]
        if _reverses(piece, start, end):
            piece = _corridor_trace(mask, start, end, half) or piece
        out.extend(tuple(map(float, point)) for point in piece[1:])
    return out


def _reverses(pixels, start, end) -> bool:
    direction = np.asarray(end, float) - np.asarray(start, float)
    length = float(np.linalg.norm(direction))
    if length < 1.0 or len(pixels) < 2:
        return False
    projected = (np.asarray(pixels, float) - np.asarray(start, float)) @ direction / length
    backward = float(np.maximum(-np.diff(projected), 0.0).sum())
    return backward > float(CURVE_FIT["reversePx"])


def _corridor_trace(mask, start, end, half: float) -> list[tuple[float, float]] | None:
    local = _corridor_mask(mask, start, end, half)
    try:
        return trace_path(
            local,
            (float(start[0]), float(start[1])),
            (float(end[0]), float(end[1])),
            margin=int(half + 12),
        ).pixels
    except ValueError:
        return None


def _corridor_mask(mask, start, end, half: float) -> np.ndarray:
    local = np.zeros_like(mask, dtype=bool)
    a = np.asarray(start, float)
    b = np.asarray(end, float)
    span = b - a
    length2 = float(span @ span)
    pad = int(half + 8)
    x0 = max(0, int(min(a[0], b[0]) - pad))
    x1 = min(mask.shape[1] - 1, int(max(a[0], b[0]) + pad))
    y0 = max(0, int(min(a[1], b[1]) - pad))
    y1 = min(mask.shape[0] - 1, int(max(a[1], b[1]) + pad))
    ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
    pts = np.column_stack([xs.ravel(), ys.ravel()]).astype(float)
    if length2 < 1e-9:
        dist = np.linalg.norm(pts - a, axis=1)
    else:
        t = np.clip(((pts - a) @ span) / length2, -0.02, 1.02)
        dist = np.linalg.norm(pts - (a + t[:, None] * span), axis=1)
    keep = (dist <= half) & mask[y0:y1 + 1, x0:x1 + 1].ravel()
    local[y0:y1 + 1, x0:x1 + 1].reshape(-1)[keep] = True
    for point in (a, b):
        row, col = int(round(point[1])), int(round(point[0]))
        local[max(0, row - 2):row + 3, max(0, col - 2):col + 3] = True
    return local


def _repair_spikes(pixels: list[tuple[float, float]]) -> list[tuple[float, float]]:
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


def _smooth(pixels: list[tuple[float, float]], radius: int) -> list[tuple[float, float]]:
    pts = np.asarray(pixels, float)
    if radius <= 0 or len(pts) < 3:
        return [tuple(map(float, point)) for point in pts]
    kernel = np.ones(2 * radius + 1) / (2 * radius + 1)
    padded = np.pad(pts, ((radius, radius), (0, 0)), mode="edge")
    xs = np.convolve(padded[:, 0], kernel, mode="valid")
    ys = np.convolve(padded[:, 1], kernel, mode="valid")
    xs[0], ys[0] = pts[0]
    xs[-1], ys[-1] = pts[-1]
    return list(zip(map(float, xs), map(float, ys)))
