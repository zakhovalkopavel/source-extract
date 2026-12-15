"""
source_extract.diagrams.detection.frame_detector — Find the plot frame of a binary diagram.
"""
from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.models.frame import Frame

_EDGE_WINDOW = 50
_OVERLAP_MERGE = 0.35


def detect_frame(mask: np.ndarray, search_box: tuple[int, int, int, int]) -> Frame:
    """Frame lines inside ``search_box`` (x0, y0, x1, y1).

    The frame is built from the largest connected ink component that spans at
    least 70 % of the box in one direction and 50 % in both, joined with any
    overlapping pieces of the same plate (gaps in a printed frame line can
    split one diagram into two components). Each edge is refined by a robust
    line fit through the outermost ink run of the united component.
    """
    x0, y0, x1, y1 = search_box
    sub = mask[y0:y1, x0:x1].astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(sub, connectivity=8)
    width, height = x1 - x0, y1 - y0
    candidates: list[int] = []
    for index in range(1, count):
        bx, by, bw, bh, _ = stats[index]
        if bw >= 0.7 * width or bh >= 0.7 * height:
            if bw >= 0.5 * width and bh >= 0.5 * height:
                candidates.append(int(index))
    if not candidates:
        raise ValueError(f"no frame found in search box {search_box}")
    chosen = _merged_components(candidates, stats)
    component = np.zeros(labels.shape, dtype=bool)
    for index in chosen:
        component |= labels == index
    ys, xs = np.where(component)
    bx, by = int(xs.min()), int(ys.min())
    bw = int(xs.max() - bx + 1)
    bh = int(ys.max() - by + 1)

    bottom, w_bottom = _fit_horizontal(component, bx, bx + bw, by + bh - _EDGE_WINDOW, by + bh, lowest=True)
    top, w_top = _fit_horizontal(component, bx, bx + bw, by, by + _EDGE_WINDOW, lowest=False)
    left, w_left = _fit_vertical(component, by, by + bh, bx, bx + _EDGE_WINDOW, rightmost=False)
    right, w_right = _fit_vertical(component, by, by + bh, bx + bw - _EDGE_WINDOW, bx + bw, rightmost=True)

    def shift_h(line):  # sub-image → page coordinates for y = a + s·x
        a, s = line
        return (a + y0 - s * x0, s)

    def shift_v(line):  # x = a + s·y
        a, s = line
        return (a + x0 - s * y0, s)

    return Frame(
        top=shift_h(top),
        bottom=shift_h(bottom),
        left=shift_v(left),
        right=shift_v(right),
        line_width=float(np.median([w_bottom, w_top, w_left, w_right])),
    )


def _merged_components(candidates: list[int], stats: np.ndarray) -> list[int]:
    """Unite overlapping large ink pieces that belong to one printed frame."""
    remaining = sorted(
        candidates,
        key=lambda index: int(stats[index, 2]) * int(stats[index, 3]),
        reverse=True,
    )
    chosen = [remaining.pop(0)]
    changed = True
    while changed:
        changed = False
        kept: list[int] = []
        for index in remaining:
            if any(_overlap_fraction(stats, index, other) >= _OVERLAP_MERGE for other in chosen):
                chosen.append(index)
                changed = True
            else:
                kept.append(index)
        remaining = kept
    return chosen


def _overlap_fraction(stats: np.ndarray, left: int, right: int) -> float:
    lx, ly, lw, lh = (int(value) for value in stats[left, :4])
    rx, ry, rw, rh = (int(value) for value in stats[right, :4])
    x0 = max(lx, rx)
    y0 = max(ly, ry)
    x1 = min(lx + lw, rx + rw)
    y1 = min(ly + lh, ry + rh)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    intersection = (x1 - x0) * (y1 - y0)
    return intersection / min(lw * lh, rw * rh)


def _runs(column: np.ndarray) -> list[tuple[int, int]]:
    padded = np.concatenate([[0], column.astype(np.int8), [0]])
    diff = np.diff(padded)
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1) - 1
    return list(zip(starts, ends))


def _robust_line(xs: np.ndarray, ys: np.ndarray) -> tuple[float, float]:
    keep = np.ones(len(xs), bool)
    fit = (float(np.median(ys)), 0.0)
    for _ in range(5):
        if keep.sum() < 2:
            break
        slope, offset = np.polyfit(xs[keep], ys[keep], 1)
        fit = (float(offset), float(slope))
        residual = np.abs(ys - (offset + slope * xs))
        new_keep = residual <= max(1.5, 2.5 * np.median(residual[keep]))
        if np.array_equal(new_keep, keep):
            break
        keep = new_keep
    return fit


def _fit_horizontal(component, xa, xb, ya, yb, lowest: bool):
    ya, yb = max(0, ya), min(component.shape[0], yb)
    margin = int(0.05 * (xb - xa))
    xs, ys, widths = [], [], []
    for x in range(xa + margin, xb - margin, 3):
        runs = _runs(component[ya:yb, x])
        if not runs:
            continue
        start, end = runs[-1] if lowest else runs[0]
        xs.append(x)
        ys.append(ya + (start + end) / 2.0)
        widths.append(end - start + 1)
    if len(xs) < 10:
        raise ValueError("frame edge not found")
    return _robust_line(np.array(xs, float), np.array(ys, float)), float(np.median(widths))


def _fit_vertical(component, ya, yb, xa, xb, rightmost: bool):
    xa, xb = max(0, xa), min(component.shape[1], xb)
    margin = int(0.05 * (yb - ya))
    ys, xs, widths = [], [], []
    for y in range(ya + margin, yb - margin, 3):
        runs = _runs(component[y, xa:xb])
        if not runs:
            continue
        start, end = runs[-1] if rightmost else runs[0]
        ys.append(y)
        xs.append(xa + (start + end) / 2.0)
        widths.append(end - start + 1)
    if len(ys) < 10:
        raise ValueError("frame edge not found")
    return _robust_line(np.array(ys, float), np.array(xs, float)), float(np.median(widths))
