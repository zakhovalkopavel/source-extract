"""
source_extract.diagrams.detection.axis_pointer_mask — Drop straight H/V guide strokes.

On aqueous salt–water diagrams, long straight horizontal and vertical strokes
are axis pointers or hydrate guides. A freezing or boiling curve may be locally
flat and still change slope, so those curved strokes stay on the trace mask.
"""
from __future__ import annotations

import numpy as np

from source_extract.diagrams.models.frame import Frame
from source_extract.diagrams.models.measured_line import MeasuredLine

_BAND = 8
_SLOPE_TOL = 0.02
_RMS_TOL = 3.0
_WIDTH_FRAC = 0.25
_HEIGHT_FRAC = 0.25
_CROSS_PX = 3
_GUIDE_THICK_PX = 14


def clear_axis_pointers(
    mask: np.ndarray,
    frame: Frame,
    horizontals: list[MeasuredLine] | None = None,
    verticals: list[tuple[float, float, float]] | None = None,
    horizontal_slope: float = 0.0,
    vertical_slope: float = 0.0,
) -> np.ndarray:
    """Copy of ``mask`` without straight guide strokes.

    A detected line is cleared only when its stroke slope stays within
    ``_SLOPE_TOL`` of the frame slope. Curved strokes, including a boiling
    curve that is solid and nearly flat before it becomes dashed, are kept.
    Crossings stay so a curve that meets a guide remains continuous.
    """
    out = np.array(mask, dtype=bool, copy=True)
    for line in horizontals or []:
        if _horizontal_is_guide(mask, line, horizontal_slope):
            _clear_horizontal_guide(out, mask, line)
    for x_level, y_top, y_bottom in verticals or []:
        if _vertical_is_guide(mask, x_level, y_top, y_bottom, vertical_slope):
            _clear_vertical_guide(out, mask, x_level, y_top, y_bottom)
    _clear_flat_runs(out, mask, frame, horizontal_slope, vertical_slope)
    return out


def _horizontal_is_guide(mask: np.ndarray, line: MeasuredLine, frame_slope: float) -> bool:
    xs, ys = _horizontal_centers(mask, line)
    return _is_straight_guide(xs, ys, frame_slope)


def _vertical_is_guide(
    mask: np.ndarray,
    x_level: float,
    y_top: float,
    y_bottom: float,
    frame_slope: float,
) -> bool:
    ys, xs = _vertical_centers(mask, x_level, y_top, y_bottom)
    return _is_straight_guide(ys, xs, frame_slope)


def _is_straight_guide(along: np.ndarray, across: np.ndarray, frame_slope: float) -> bool:
    if len(along) < 8:
        return False
    slope, intercept = np.polyfit(along, across, 1)
    residual = across - (intercept + slope * along)
    rms = float(np.sqrt(np.mean(residual ** 2)))
    return abs(float(slope) - frame_slope) <= _SLOPE_TOL and rms <= _RMS_TOL


def _horizontal_centers(mask: np.ndarray, line: MeasuredLine) -> tuple[np.ndarray, np.ndarray]:
    half = max(_BAND, int(np.ceil(line.thickness)) + 3)
    xs: list[float] = []
    ys: list[float] = []
    y_ref = int(round(line.y_level))
    for x in range(int(line.x_start), int(line.x_end) + 1, 2):
        centre = _band_center(mask[:, x] if 0 <= x < mask.shape[1] else None, y_ref, half, mask.shape[0])
        if centre is None:
            continue
        xs.append(float(x))
        ys.append(centre)
    return np.array(xs), np.array(ys)


def _vertical_centers(
    mask: np.ndarray,
    x_level: float,
    y_top: float,
    y_bottom: float,
) -> tuple[np.ndarray, np.ndarray]:
    half = _BAND
    x_ref = int(round(x_level))
    ys: list[float] = []
    xs: list[float] = []
    for y in range(int(y_top), int(y_bottom) + 1, 2):
        if not (0 <= y < mask.shape[0]):
            continue
        centre = _band_center(mask[y, :], x_ref, half, mask.shape[1])
        if centre is None:
            continue
        ys.append(float(y))
        xs.append(centre)
    return np.array(ys), np.array(xs)


def _band_center(line: np.ndarray | None, ref: int, half: int, limit: int) -> float | None:
    if line is None:
        return None
    start = max(0, ref - half)
    stop = min(limit, ref + half + 1)
    ink = np.flatnonzero(line[start:stop])
    if len(ink) == 0:
        return None
    runs: list[tuple[int, int]] = []
    run_start = run_end = int(ink[0])
    for value in ink[1:]:
        value = int(value)
        if value <= run_end + 1:
            run_end = value
        else:
            runs.append((run_start, run_end))
            run_start = run_end = value
    runs.append((run_start, run_end))
    chosen = min(runs, key=lambda run: abs(start + (run[0] + run[1]) / 2.0 - ref))
    return start + (chosen[0] + chosen[1]) / 2.0


def _clear_horizontal_guide(out: np.ndarray, mask: np.ndarray, line: MeasuredLine) -> None:
    half = max(_BAND, int(np.ceil(line.thickness)) + 3)
    y_ref = int(round(line.y_level))
    for x in range(max(0, int(line.x_start)), min(mask.shape[1], int(line.x_end) + 1)):
        run = _ink_run(mask[:, x], y_ref, half)
        if run is None:
            continue
        top, bottom = run
        if bottom - top + 1 > _GUIDE_THICK_PX:
            continue
        if _continues(mask, x, top - 1, -1) or _continues(mask, x, bottom + 1, 1):
            continue
        out[top:bottom + 1, x] = False


def _clear_vertical_guide(
    out: np.ndarray,
    mask: np.ndarray,
    x_level: float,
    y_top: float,
    y_bottom: float,
) -> None:
    x_ref = int(round(x_level))
    for y in range(max(0, int(y_top)), min(mask.shape[0], int(y_bottom) + 1)):
        run = _ink_run(mask[y, :], x_ref, _BAND)
        if run is None:
            continue
        left, right = run
        if right - left + 1 > _GUIDE_THICK_PX:
            continue
        if _continues_row(mask, y, left - 1, -1) or _continues_row(mask, y, right + 1, 1):
            continue
        out[y, left:right + 1] = False


def _ink_run(line: np.ndarray, ref: int, half: int) -> tuple[int, int] | None:
    start = max(0, ref - half)
    stop = min(len(line), ref + half + 1)
    ink = np.flatnonzero(line[start:stop])
    if len(ink) == 0:
        return None
    runs: list[tuple[int, int]] = []
    run_start = run_end = int(ink[0])
    for value in ink[1:]:
        value = int(value)
        if value <= run_end + 1:
            run_end = value
        else:
            runs.append((run_start, run_end))
            run_start = run_end = value
    runs.append((run_start, run_end))
    chosen = min(runs, key=lambda run: abs(start + (run[0] + run[1]) / 2.0 - ref))
    return start + chosen[0], start + chosen[1]


def _continues(mask: np.ndarray, x: int, y: int, step: int) -> bool:
    for _ in range(_CROSS_PX):
        if not (0 <= y < mask.shape[0] and 0 <= x < mask.shape[1]):
            return False
        if mask[y, x]:
            return True
        y += step
    return False


def _continues_row(mask: np.ndarray, y: int, x: int, step: int) -> bool:
    for _ in range(_CROSS_PX):
        if not (0 <= y < mask.shape[0] and 0 <= x < mask.shape[1]):
            return False
        if mask[y, x]:
            return True
        x += step
    return False


def _clear_flat_runs(
    out: np.ndarray,
    mask: np.ndarray,
    frame: Frame,
    horizontal_slope: float,
    vertical_slope: float,
) -> None:
    corners = frame.corners()
    x0 = int(np.floor(min(corners["topLeft"][0], corners["bottomLeft"][0])))
    x1 = int(np.ceil(max(corners["topRight"][0], corners["bottomRight"][0])))
    y0 = int(np.floor(min(corners["topLeft"][1], corners["topRight"][1])))
    y1 = int(np.ceil(max(corners["bottomLeft"][1], corners["bottomRight"][1])))
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(out.shape[1], x1), min(out.shape[0], y1)
    width, height = x1 - x0, y1 - y0
    if width < 10 or height < 10:
        return
    min_h = max(30, int(_WIDTH_FRAC * width))
    min_v = max(30, int(_HEIGHT_FRAC * height))
    for row in range(y0, y1):
        for start, end in _runs(out[row, x0:x1], min_h):
            line = MeasuredLine(float(row), float(row), float(row), float(x0 + start), float(x0 + end), 0.0)
            if _horizontal_is_guide(mask, line, horizontal_slope):
                _clear_horizontal_guide(out, mask, line)
    for col in range(x0, x1):
        for start, end in _runs(out[y0:y1, col], min_v):
            if _vertical_is_guide(mask, float(col), float(y0 + start), float(y0 + end), vertical_slope):
                _clear_vertical_guide(out, mask, float(col), float(y0 + start), float(y0 + end))


def _runs(line: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    padded = np.concatenate([[False], line.astype(bool), [False]])
    diff = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(diff == 1)
    ends = np.flatnonzero(diff == -1) - 1
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s + 1 >= min_len]
