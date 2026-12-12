"""
source_extract.diagrams.tracing.snap_trace_mark — Move a trace mark onto the nearest stroke.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.constants.curve_fit import CURVE_FIT


def snap_trace_mark(mask: np.ndarray, point: tuple[float, float]) -> tuple[float, float]:
    """``point`` when it already lies on ink, else the nearest ink pixel within the snap distance.

    A mark farther from ink than that distance stays where it was placed.
    """
    x = int(round(point[0]))
    y = int(round(point[1]))
    if 0 <= y < mask.shape[0] and 0 <= x < mask.shape[1] and mask[y, x]:
        return (float(point[0]), float(point[1]))
    radius = int(CURVE_FIT["traceSnapPx"])
    y0 = max(0, y - radius)
    y1 = min(mask.shape[0], y + radius + 1)
    x0 = max(0, x - radius)
    x1 = min(mask.shape[1], x + radius + 1)
    ys, xs = np.nonzero(mask[y0:y1, x0:x1])
    if len(xs) == 0:
        return (float(point[0]), float(point[1]))
    dx = xs + x0 - point[0]
    dy = ys + y0 - point[1]
    index = int(np.argmin(dx * dx + dy * dy))
    if float(np.hypot(dx[index], dy[index])) > float(CURVE_FIT["traceSnapPx"]):
        return (float(point[0]), float(point[1]))
    return (float(xs[index] + x0), float(ys[index] + y0))
