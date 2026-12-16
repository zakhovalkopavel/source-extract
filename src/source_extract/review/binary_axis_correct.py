"""Correct one temperature tick and remap the stored binary points."""

from __future__ import annotations

import json
from typing import Any, Sequence

from source_extract.review import review_paths as RP
from source_extract.review.binary_axes import AxisMap, axes_from_digitization
from source_extract.review.liquidus_curve_refresh import refresh_liquidus_fits
from source_extract.review.round_plot_temperature import round_plot_temperature
from source_extract.review.session_persist import _push_undo, save_session

_SAME_TICK = 0.05
_BOILING_T_C = 100.0


def correct_y_tick(
    session: dict[str, Any],
    *,
    image_pixel: Sequence[float],
    temperature: float,
    composition_wt: float = 0.0,
) -> dict[str, Any]:
    """Move the coordinate system so the click is ``(composition_wt, temperature)``.

    The click is projected along the frame lean. Both tick rows shift by the
    same amount, so spacing stays and the typed point lies on the axis.
    ``composition_wt`` is wt% of the x-component (0% salt is 100% H2O). A
    partial plot uses another percent. 0 °C also sets L0.0 there; 100 °C sets
    the boiling end that meets the axis.
    """
    draft = session.get("draft") or {}
    axes = axes_from_digitization(draft)
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze / pd-extract")
    origin = session["image"]["pageOrigin"]
    page = [float(image_pixel[0]) + float(origin[0]), float(image_pixel[1]) + float(origin[1])]
    _push_undo(session)
    pixels = _snapshot_pixels(draft, axes)
    x_level, y_level = axes.level(float(page[0]), float(page[1]))
    composition = float(composition_wt)
    x_values, x_pixels = _shifted(list(axes.x.values), list(axes.x.pixels), composition, float(x_level))
    y_values, y_pixels = _shifted(list(axes.y.values), list(axes.y.pixels), float(temperature), float(y_level))
    _write_axes(draft, x_values, x_pixels, y_values, y_pixels)
    new_axes = axes_from_digitization(draft)
    if new_axes is None:
        raise ValueError("Corrected axes could not be read")
    _restore_points(draft, pixels, new_axes)
    for branch in draft.get("liquidus") or []:
        refresh_liquidus_fits(session, branch)
    if abs(float(temperature)) <= _SAME_TICK:
        _move_l0(draft, composition)
        first = (draft.get("liquidus") or [None])[0]
        if isinstance(first, dict):
            refresh_liquidus_fits(session, first)
            _move_l0(draft, composition)
    if abs(float(temperature) - _BOILING_T_C) <= _SAME_TICK:
        boiling = _move_boiling(draft, composition)
        if isinstance(boiling, dict):
            refresh_liquidus_fits(session, boiling)
            _move_boiling(draft, composition)
    _write_config(session, x_values, x_pixels, y_values, y_pixels, composition, float(temperature))
    session["_lastMoveNote"] = (
        f"Axis point: {composition:g}% at {round_plot_temperature(temperature)} °C"
    )
    save_session(session)
    return session


def _move_l0(draft: dict[str, Any], composition: float) -> None:
    """Place L0.0 on the temperature axis at the typed composition and 0 °C."""
    liquidus = draft.get("liquidus") or []
    if not liquidus:
        return
    points = liquidus[0].get("points")
    if not isinstance(points, list) or not points:
        return
    first = points[0]
    if not isinstance(first, (list, tuple)) or len(first) < 2:
        return
    points[0] = [round(float(composition), 1), 0.0]


def _move_boiling(draft: dict[str, Any], composition: float) -> dict[str, Any] | None:
    """Place the boiling end that meets the axis at the typed composition and 100 °C."""
    for branch in draft.get("liquidus") or []:
        if str(branch.get("phase") or "").lower() != "boiling":
            continue
        points = branch.get("points")
        if not isinstance(points, list) or not points:
            return None
        first = points[0]
        last = points[-1]
        if not isinstance(first, (list, tuple)) or len(first) < 2:
            return None
        if not isinstance(last, (list, tuple)) or len(last) < 2:
            return None
        use_first = abs(float(first[0]) - composition) <= abs(float(last[0]) - composition)
        index = 0 if use_first else -1
        points[index] = [round(float(composition), 1), _BOILING_T_C]
        return branch
    return None


def _snapshot_pixels(draft: dict[str, Any], axes) -> dict[str, Any]:
    liquidus: list[list[tuple[float, float]]] = []
    for branch in draft.get("liquidus") or []:
        row: list[tuple[float, float]] = []
        for point in branch.get("points") or []:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                row.append(axes.to_pixel(float(point[0]), float(point[1])))
        liquidus.append(row)
    invariants: list[tuple[float, float]] = []
    for inv in draft.get("invariantPoints") or []:
        src = (inv.get("sources") or [{}])[0]
        page = src.get("pixel")
        if isinstance(page, (list, tuple)) and len(page) == 2:
            invariants.append((float(page[0]), float(page[1])))
            continue
        wt = float((inv.get("liquid_wt") or {}).get(axes.x_component, 0.0))
        temp = float(inv.get("temperature_C") or 0.0)
        invariants.append(axes.to_pixel(wt, temp))
    return {"liquidus": liquidus, "invariants": invariants}


def _shifted(
    values: list[float],
    pixels: list[float],
    value: float,
    target_pixel: float,
) -> tuple[list[float], list[float]]:
    """Translate every tick so ``value`` lands on ``target_pixel``."""
    current = AxisMap(tuple(values), tuple(pixels)).to_pixel(float(value))
    delta = float(target_pixel) - float(current)
    return list(values), [float(pixel) + delta for pixel in pixels]


def _write_axes(
    draft: dict[str, Any],
    x_values: list[float],
    x_pixels: list[float],
    y_values: list[float],
    y_pixels: list[float],
) -> None:
    digitization = draft.setdefault("digitization", {})
    axes = dict(digitization.get("axes") or {})
    x_axis = dict(axes.get("x") or {})
    x_axis["values"] = x_values
    x_axis["pixels"] = x_pixels
    y_axis = dict(axes.get("y") or {})
    y_axis["values"] = y_values
    y_axis["pixels"] = y_pixels
    axes["x"] = x_axis
    axes["y"] = y_axis
    digitization["axes"] = axes
    text = str(digitization.get("calibration") or "")
    y_pairs = ", ".join(f"{value}→{pixel:.1f}" for value, pixel in zip(y_values, y_pixels))
    marker = "y: ticks °C "
    if marker in text:
        head, tail = text.split(marker, 1)
        rest = tail.split(";", 1)
        text = head + marker + y_pairs + (";" + rest[1] if len(rest) > 1 else "")
    else:
        text = (text + "; " if text else "") + marker + y_pairs
    digitization["calibration"] = text


def _restore_points(draft: dict[str, Any], pixels: dict[str, Any], axes) -> None:
    for branch, row in zip(draft.get("liquidus") or [], pixels["liquidus"]):
        points = []
        for page in row:
            wt, temp = axes.to_data(page[0], page[1])
            points.append([round(float(wt), 1), round(float(temp), 1)])
        branch["points"] = points
    x_name = axes.x_component
    other = axes.other_component
    for inv, page in zip(draft.get("invariantPoints") or [], pixels["invariants"]):
        wt, temp = axes.to_data(page[0], page[1])
        inv["liquid_wt"] = {
            x_name: round(float(wt), 2),
            other: round(100.0 - float(wt), 2),
        }
        inv["temperature_C"] = round_plot_temperature(temp)
        sources = inv.setdefault("sources", [{}])
        if not sources:
            sources.append({})
            inv["sources"] = sources
        sources[0]["pixel"] = [round(float(page[0]), 1), round(float(page[1]), 1)]


def _write_config(
    session: dict[str, Any],
    x_values: list[float],
    x_pixels: list[float],
    y_values: list[float],
    y_pixels: list[float],
    composition: float,
    temperature: float,
) -> None:
    system_id = str(session.get("systemId") or "")
    if not system_id:
        return
    adapter_id = session.get("adapterId")
    try:
        with RP.using_adapter(str(adapter_id) if adapter_id else None):
            path = RP.dataset_dir() / "configs" / f"{system_id}.config.json"
            if not path.is_file():
                return
            data = json.loads(path.read_text(encoding="utf-8"))
            axes = dict(data.get("axes") or {})
            x_axis = dict(axes.get("x") or {})
            x_axis["ticks"] = x_values
            x_axis["tickPixels"] = x_pixels
            y_axis = dict(axes.get("y") or {})
            y_axis["ticks"] = y_values
            y_axis["tickPixels"] = y_pixels
            axes["x"] = x_axis
            axes["y"] = y_axis
            data["axes"] = axes
            ends = dict(data.get("endMembers") or {})
            if abs(temperature) <= _SAME_TICK:
                ends["ice"] = {"x": float(composition), "labelTemperature": 0.0}
            if abs(temperature - _BOILING_T_C) <= _SAME_TICK:
                ends["boiling"] = {"x": float(composition), "labelTemperature": _BOILING_T_C}
            if ends:
                data["endMembers"] = ends
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        return
