"""
source_extract.diagrams.tracing.curve_segment_fitter — Lowest-degree fit of one span between two anchors.
"""
from __future__ import annotations

import numpy as np

import math

from source_extract.diagrams.constants.curve_fit import CURVE_FIT
from source_extract.diagrams.models.binary_calibration import BinaryCalibration
from source_extract.diagrams.tracing.average_line_filter import filter_average_line
from source_extract.diagrams.tracing.critical_point_finder import count_turns, find_critical_points


def fit_curve_segment(
    stroke: list[tuple[float, float]],
    start: tuple[float, float],
    end: tuple[float, float],
    calibration: BinaryCalibration,
    *,
    max_degree: int,
    manual: bool = False,
    mask=None,
    origin: tuple[float, float] = (0.0, 0.0),
) -> dict:
    """One span from ``start`` to ``end`` in ``[wt%, °C]``.

    A single-valued span is an explicit polynomial. A span with two values of
    the dependent coordinate for one independent coordinate is parametric.
    Degree 2 is kept when its offset outside the printed stroke is under one
    line thickness. A span that turns several times may use degree 3 or 4.
    A manual span uses at most a cubic and rejects an interior critical point.
    """
    stroke = filter_average_line(list(stroke))
    data = [calibration.to_data(px, py) for px, py in stroke] or [start, end]
    if manual:
        return _manual_fit(data, stroke, start, end, calibration, max_degree)
    from source_extract.diagrams.tracing.printed_stroke_offset import line_thickness, outside_edge_offset

    thickness = line_thickness(stroke, mask, origin)
    prefer = float(CURVE_FIT["preferOffsetThickness"]) * thickness
    allowed = min(max_degree, int(CURVE_FIT["preferredDegree"]))
    if count_turns(stroke) >= int(CURVE_FIT["severalTurns"]):
        allowed = max_degree
    fitted: list[tuple[dict, float]] = []
    for kind, variable in _representations(data, start, end):
        for degree in range(1, allowed + 1):
            fit = _fit(kind, variable, degree, data, start, end)
            fit["maxDeviation_px"] = _deviation(stroke, fit, calibration)
            if _strays(stroke, fit, calibration):
                continue
            fitted.append((fit, outside_edge_offset(fit, stroke, calibration, mask, origin)))
    if not fitted:
        fit = _fit("explicit", "wt", 1, data, start, end)
        fit["maxDeviation_px"] = _deviation(stroke, fit, calibration)
        return fit
    straight = float(CURVE_FIT["straightOffsetPx"])
    lines = [item for item in fitted if item[0]["degree"] == 1 and item[1] <= straight]
    if lines:
        lines.sort(key=lambda item: (0 if item[0]["kind"] == "explicit" else 1, item[1]))
        return lines[0][0]
    preferred = [
        item
        for item in fitted
        if item[0]["degree"] == int(CURVE_FIT["preferredDegree"]) and item[1] < prefer
    ]
    if preferred:
        preferred.sort(key=lambda item: (0 if item[0]["kind"] == "explicit" else 1, item[1]))
        return preferred[0][0]
    higher = [item for item in fitted if item[0]["degree"] > int(CURVE_FIT["preferredDegree"]) and item[1] < prefer]
    if higher:
        higher.sort(key=lambda item: (item[0]["degree"], 0 if item[0]["kind"] == "explicit" else 1, item[1]))
        return higher[0][0]
    curved = [item for item in fitted if item[0]["degree"] > 1]
    pool = curved or fitted
    pool.sort(key=lambda item: (item[1], item[0]["degree"]))
    return pool[0][0]


def evaluate_fit(fit: dict, calibration: BinaryCalibration) -> list[tuple[float, float]]:
    """Page pixels along one stored fit, about every sample step."""
    samples = _samples(fit)
    return [calibration.to_pixel(float(wt), float(temp)) for wt, temp in samples]


def _representations(
    data: list[tuple[float, float]],
    start: tuple[float, float],
    end: tuple[float, float],
) -> list[tuple[str, str]]:
    wt_back = _backtrack([p[0] for p in data], start[0], end[0])
    t_back = _backtrack([p[1] for p in data], start[1], end[1])
    wt_ok = wt_back <= float(CURVE_FIT["monotoneWt"]) and abs(end[0] - start[0]) > float(CURVE_FIT["monotoneWt"])
    t_ok = t_back <= float(CURVE_FIT["monotoneC"]) and abs(end[1] - start[1]) > float(CURVE_FIT["monotoneC"])
    found: list[tuple[str, str]] = []
    if wt_ok:
        found.append(("explicit", "wt"))
    if t_ok:
        found.append(("explicit", "temperature"))
    found.append(("parametric", "u"))
    return found


def _manual_fit(data, stroke, start, end, calibration, max_degree) -> dict:
    tolerance = float(CURVE_FIT["tolerancePx"])
    chosen: list[dict] = []
    fallback: list[dict] = []
    for kind, variable in _representations(data, start, end):
        fit = _best_degree(kind, variable, data, stroke, start, end, calibration, max_degree, True)
        if fit is None:
            continue
        fallback.append(fit)
        if fit["maxDeviation_px"] <= tolerance:
            chosen.append(fit)
    if chosen:
        chosen.sort(key=lambda item: (item["degree"], 0 if item["kind"] == "explicit" else 1, item["maxDeviation_px"]))
        return chosen[0]
    if fallback:
        fallback.sort(key=lambda item: (item["maxDeviation_px"], item["degree"]))
        return fallback[0]
    fit = _fit("explicit", "wt", 1, data, start, end)
    fit["maxDeviation_px"] = _deviation(stroke, fit, calibration)
    return fit


def _best_degree(kind, variable, data, stroke, start, end, calibration, max_degree, manual) -> dict | None:
    best: dict | None = None
    for degree in range(1, max_degree + 1):
        fit = _fit(kind, variable, degree, data, start, end)
        fit["maxDeviation_px"] = _deviation(stroke, fit, calibration)
        if _strays(stroke, fit, calibration):
            continue
        if fit["maxDeviation_px"] > float(CURVE_FIT["tolerancePx"]):
            refined = _refine(kind, variable, degree, data, stroke, start, end, calibration)
            if refined is not None and refined["maxDeviation_px"] < fit["maxDeviation_px"]:
                fit = refined
        if manual and degree > 1 and _has_interior_critical(fit, calibration):
            continue
        if best is None or fit["maxDeviation_px"] < best["maxDeviation_px"] - 1e-6:
            best = fit
        if fit["maxDeviation_px"] <= float(CURVE_FIT["tolerancePx"]):
            return fit
    return best


def _backtrack(values: list[float], start: float, end: float) -> float:
    if len(values) < 2:
        return 0.0
    direction = 1.0 if end >= start else -1.0
    previous = start
    worst = 0.0
    for value in values:
        step = (value - previous) * direction
        if step < 0.0:
            worst = max(worst, -step)
        else:
            previous = value
    return worst


def _fit(kind, variable, degree, data, start, end) -> dict:
    if kind == "explicit":
        coefficients = _explicit(variable, degree, data, start, end)
        return {
            "kind": "explicit",
            "variable": variable,
            "degree": degree,
            "coefficients": coefficients,
            "from": [start[0], start[1]],
            "to": [end[0], end[1]],
        }
    x_coeff, y_coeff = _parametric(degree, data, start, end)
    return {
        "kind": "parametric",
        "degree": degree,
        "x": x_coeff,
        "y": y_coeff,
        "from": [start[0], start[1]],
        "to": [end[0], end[1]],
    }


def _explicit(variable, degree, data, start, end, weights=None) -> list[float]:
    axis = 0 if variable == "wt" else 1
    other = 1 - axis
    x0, x1 = start[axis], end[axis]
    y0, y1 = start[other], end[other]
    span = x1 - x0
    if abs(span) < 1e-9 or degree == 1 or len(data) < 3:
        return _line(y0, y1, x0, x1, degree)
    xs = np.array([p[axis] for p in data], float)
    ys = np.array([p[other] for p in data], float)
    u = np.clip((xs - x0) / span, 0.0, 1.0)
    base = y0 * (1.0 - u) + y1 * u
    weight = u * (1.0 - u)
    columns = [weight * u ** k for k in range(degree - 1)]
    design = np.column_stack(columns)
    target = ys - base
    if weights is not None:
        scale = np.sqrt(np.maximum(weights, 1e-12))
        design = design * scale[:, None]
        target = target * scale
    coeff, *_ = np.linalg.lstsq(design, target, rcond=None)
    return _expand(y0, y1, x0, span, coeff, degree)


def _line(y0, y1, x0, x1, degree) -> list[float]:
    span = x1 - x0
    slope = 0.0 if abs(span) < 1e-9 else (y1 - y0) / span
    intercept = y0 - slope * x0
    coeffs = [intercept, slope]
    coeffs.extend([0.0] * max(0, degree - 1))
    return coeffs[: degree + 1]


def _expand(y0, y1, x0, span, bend, degree) -> list[float]:
    """Polynomial in the raw coordinate, ascending degree, through both ends."""
    # y = y0 + (y1-y0) u + u(1-u) * sum b_k u^k, u = (x-x0)/span
    u_poly = np.zeros(degree + 1)
    u_poly[0] = y0
    slope = (y1 - y0)
    # (y1-y0) u
    u_poly[1] += slope
    for k, b in enumerate(bend):
        # b * u^(k+1) * (1-u) = b u^(k+1) - b u^(k+2)
        u_poly[k + 1] += b
        if k + 2 <= degree:
            u_poly[k + 2] -= b
    # substitute u = (x - x0) / span
    raw = np.zeros(degree + 1)
    for power, coeff in enumerate(u_poly):
        if abs(coeff) < 1e-15:
            continue
        for j in range(power + 1):
            raw[j] += coeff * _binom(power, j) * ((-x0) ** (power - j)) / (span ** power)
    return [float(v) for v in raw]


def _binom(n: int, k: int) -> float:
    return float(math.comb(n, k))


def _parametric(degree, data, start, end, weights=None) -> tuple[list[float], list[float]]:
    if len(data) < 2:
        data = [start, end]
    pts = np.asarray(data, float)
    step = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    chord = np.concatenate([[0.0], np.cumsum(step)])
    total = float(chord[-1])
    u = chord / total if total > 1e-9 else np.linspace(0.0, 1.0, len(pts))
    return (
        _axis_poly(u, pts[:, 0], start[0], end[0], degree, weights),
        _axis_poly(u, pts[:, 1], start[1], end[1], degree, weights),
    )


def _refine(kind, variable, degree, data, stroke, start, end, calibration) -> dict | None:
    """Reweight the least-squares fit so the largest stroke gap shrinks."""
    if degree < 2 or len(stroke) < 3:
        return None
    weights = np.ones(len(stroke))
    best: dict | None = None
    floor = float(CURVE_FIT["refineFloorPx"])
    power = float(CURVE_FIT["refinePower"])
    for _ in range(int(CURVE_FIT["refineRounds"])):
        fit = _weighted_fit(kind, variable, degree, data, start, end, weights)
        fit["maxDeviation_px"] = _deviation(stroke, fit, calibration)
        if _strays(stroke, fit, calibration):
            return best
        if best is None or fit["maxDeviation_px"] < best["maxDeviation_px"] - 1e-6:
            best = fit
        if fit["maxDeviation_px"] <= float(CURVE_FIT["tolerancePx"]) and best is fit:
            return fit
        dist = _point_gaps(stroke, fit, calibration)
        weights = weights * np.maximum(dist, floor) ** power
        weights /= float(weights.mean())
    return best


def _weighted_fit(kind, variable, degree, data, start, end, weights) -> dict:
    if kind == "explicit":
        coefficients = _explicit(variable, degree, data, start, end, weights)
        return {
            "kind": "explicit",
            "variable": variable,
            "degree": degree,
            "coefficients": coefficients,
            "from": [start[0], start[1]],
            "to": [end[0], end[1]],
        }
    x_coeff, y_coeff = _parametric(degree, data, start, end, weights)
    return {
        "kind": "parametric",
        "degree": degree,
        "x": x_coeff,
        "y": y_coeff,
        "from": [start[0], start[1]],
        "to": [end[0], end[1]],
    }


def _point_gaps(stroke, fit, calibration: BinaryCalibration) -> np.ndarray:
    curve = np.asarray(evaluate_fit(fit, calibration), float)
    samples = np.asarray(stroke, float)
    best = np.full(len(samples), np.inf)
    for a, b in zip(curve, curve[1:]):
        span = b - a
        length = float(span @ span)
        if length < 1e-12:
            dist = np.linalg.norm(samples - a, axis=1)
        else:
            t = np.clip(((samples - a) @ span) / length, 0.0, 1.0)
            dist = np.linalg.norm(samples - (a + t[:, None] * span), axis=1)
        best = np.minimum(best, dist)
    return best


def _axis_poly(u, values, y0, y1, degree, weights=None) -> list[float]:
    if degree == 1 or len(u) < 3:
        return [float(y0), float(y1 - y0)] + [0.0] * max(0, degree - 1)
    base = y0 * (1.0 - u) + y1 * u
    weight = u * (1.0 - u)
    design = np.column_stack([weight * u ** k for k in range(degree - 1)])
    target = values - base
    if weights is not None:
        scale = np.sqrt(np.maximum(weights, 1e-12))
        design = design * scale[:, None]
        target = target * scale
    coeff, *_ = np.linalg.lstsq(design, target, rcond=None)
    poly = np.zeros(degree + 1)
    poly[0] = y0
    poly[1] = y1 - y0
    for k, b in enumerate(coeff):
        poly[k + 1] += b
        if k + 2 <= degree:
            poly[k + 2] -= b
    return [float(v) for v in poly]


def _samples(fit: dict) -> list[tuple[float, float]]:
    start = fit["from"]
    end = fit["to"]
    count = 240
    ts = np.linspace(0.0, 1.0, count)
    if fit["kind"] == "parametric":
        xs = np.polyval(list(reversed(fit["x"])), ts)
        ys = np.polyval(list(reversed(fit["y"])), ts)
        return [(float(x), float(y)) for x, y in zip(xs, ys)]
    axis = 0 if fit["variable"] == "wt" else 1
    x0, x1 = start[axis], end[axis]
    xs = x0 + (x1 - x0) * ts
    ys = np.polyval(list(reversed(fit["coefficients"])), xs)
    if axis == 0:
        return [(float(x), float(y)) for x, y in zip(xs, ys)]
    return [(float(y), float(x)) for x, y in zip(xs, ys)]


def _deviation(stroke, fit, calibration: BinaryCalibration) -> float:
    if not stroke:
        return 0.0
    curve = np.asarray(evaluate_fit(fit, calibration), float)
    if len(curve) == 0:
        return 0.0
    samples = np.asarray(stroke, float)
    if len(curve) == 1:
        return float(np.linalg.norm(samples - curve[0], axis=1).max())
    best = np.full(len(samples), np.inf)
    for a, b in zip(curve, curve[1:]):
        span = b - a
        length = float(span @ span)
        if length < 1e-12:
            dist = np.linalg.norm(samples - a, axis=1)
        else:
            t = np.clip(((samples - a) @ span) / length, 0.0, 1.0)
            foot = a + t[:, None] * span
            dist = np.linalg.norm(samples - foot, axis=1)
        best = np.minimum(best, dist)
    return float(best.max())


def _strays(stroke, fit, calibration: BinaryCalibration) -> bool:
    if not stroke:
        return False
    samples = np.asarray(stroke, float)
    ends = np.asarray([
        calibration.to_pixel(fit["from"][0], fit["from"][1]),
        calibration.to_pixel(fit["to"][0], fit["to"][1]),
    ], float)
    curve = np.asarray(evaluate_fit(fit, calibration), float)
    margin = float(CURVE_FIT["fitMarginPx"])
    low = np.minimum(samples.min(axis=0), ends.min(axis=0)) - margin
    high = np.maximum(samples.max(axis=0), ends.max(axis=0)) + margin
    return bool(np.any(curve < low) or np.any(curve > high))


def _has_interior_critical(fit: dict, calibration: BinaryCalibration) -> bool:
    pixels = evaluate_fit(fit, calibration)
    return len(find_critical_points(pixels)) > 2
