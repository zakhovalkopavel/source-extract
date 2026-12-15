"""Correct one temperature tick and remap the stored binary points."""

from __future__ import annotations

import json
from typing import Any, Sequence

from source_extract.review import review_paths as RP
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.liquidus_curve_refresh import refresh_liquidus_fits
from source_extract.review.round_plot_temperature import round_plot_temperature
from source_extract.review.session_persist import _push_undo, save_session

_SAME_TICK = 0.05


def correct_y_tick(
    session: dict[str, Any],
    *,
    image_pixel: Sequence[float],
    temperature: float,
) -> dict[str, Any]:
    """Place ``temperature`` on the clicked page row and remap every stored point.

    Setting 0 °C also moves L0.0 onto that zero row (water ice end).
    """
    draft = session.get("draft") or {}
    axes = axes_from_digitization(draft)
    if axes is None:
        raise ValueError("Binary draft has no digitization.axes — run Analyze / pd-extract")
    origin = session["image"]["pageOrigin"]
    page = [float(image_pixel[0]) + float(origin[0]), float(image_pixel[1]) + float(origin[1])]
    _push_undo(session)
    pixels = _snapshot_pixels(draft, axes)
    values, tick_pixels = _replaced(list(axes.y.values), list(axes.y.pixels), float(page[1]), float(temperature))
    _write_axes(draft, values, tick_pixels)
    new_axes = axes_from_digitization(draft)
    if new_axes is None:
        raise ValueError("Corrected axes could not be read")
    _restore_points(draft, pixels, new_axes)
    for branch in draft.get("liquidus") or []:
        refresh_liquidus_fits(session, branch)
    # Pin after refit, then refit the first span from pure water at 0 °C.
    if abs(float(temperature)) <= _SAME_TICK:
        _move_l0_to_zero(draft, new_axes)
        first = (draft.get("liquidus") or [None])[0]
        if isinstance(first, dict):
            refresh_liquidus_fits(session, first)
            _move_l0_to_zero(draft, new_axes)
    _write_config(session, values, tick_pixels)
    session["_lastMoveNote"] = f"Temperature axis: {round_plot_temperature(temperature)} °C at the clicked tick"
    save_session(session)
    return session


def _move_l0_to_zero(draft: dict[str, Any], axes) -> None:
    """Place L0.0 at 100% H2O and 0 °C (ice end on the water axis)."""
    water_wt = _water_wt(draft, axes)
    if water_wt is None:
        return
    liquidus = draft.get("liquidus") or []
    if not liquidus:
        return
    points = liquidus[0].get("points")
    if not isinstance(points, list) or not points:
        return
    first = points[0]
    if not isinstance(first, (list, tuple)) or len(first) < 2:
        return
    points[0] = [round(float(water_wt), 1), 0.0]


def _water_wt(draft: dict[str, Any], axes) -> float | None:
    components = [str(name) for name in (draft.get("components") or [])]
    names = components or [str(axes.x_component), str(getattr(axes, "other_component", ""))]
    if "H2O" not in names:
        return None
    if str(axes.x_component) == "H2O":
        return 100.0
    return 0.0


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


def _replaced(
    values: list[float],
    pixels: list[float],
    pixel: float,
    temperature: float,
) -> tuple[list[float], list[float]]:
    pairs = list(zip(pixels, values))
    replaced = False
    updated: list[tuple[float, float]] = []
    for old_pixel, old_value in pairs:
        if abs(old_value - temperature) <= _SAME_TICK:
            updated.append((pixel, temperature))
            replaced = True
        else:
            updated.append((old_pixel, old_value))
    if not replaced:
        updated.append((pixel, temperature))
    updated.sort(key=lambda item: item[0])
    return [value for _pixel, value in updated], [pixel for pixel, _value in updated]


def _write_axes(draft: dict[str, Any], values: list[float], pixels: list[float]) -> None:
    digitization = draft.setdefault("digitization", {})
    axes = dict(digitization.get("axes") or {})
    y_axis = dict(axes.get("y") or {})
    y_axis["values"] = values
    y_axis["pixels"] = pixels
    axes["y"] = y_axis
    digitization["axes"] = axes
    pairs = ", ".join(f"{value}→{pixel:.1f}" for value, pixel in zip(values, pixels))
    text = str(digitization.get("calibration") or "")
    marker = "y: ticks °C "
    if marker in text:
        head, tail = text.split(marker, 1)
        rest = tail.split(";", 1)
        digitization["calibration"] = head + marker + pairs + (";" + rest[1] if len(rest) > 1 else "")
    else:
        digitization["calibration"] = (text + "; " if text else "") + marker + pairs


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


def _write_config(session: dict[str, Any], values: list[float], pixels: list[float]) -> None:
    system_id = str(session.get("systemId") or "")
    if not system_id:
        return
    adapter_id = session.get("adapterId")
    draft = session.get("draft") or {}
    try:
        with RP.using_adapter(str(adapter_id) if adapter_id else None):
            path = RP.dataset_dir() / "configs" / f"{system_id}.config.json"
            if not path.is_file():
                return
            data = json.loads(path.read_text(encoding="utf-8"))
            axes = dict(data.get("axes") or {})
            y_axis = dict(axes.get("y") or {})
            y_axis["ticks"] = values
            y_axis["tickPixels"] = pixels
            axes["y"] = y_axis
            data["axes"] = axes
            ice = ((draft.get("liquidus") or [{}])[0].get("points") or [None])[0]
            if isinstance(ice, (list, tuple)) and len(ice) >= 2 and abs(float(ice[1])) <= _SAME_TICK:
                ends = dict(data.get("endMembers") or {})
                ends["ice"] = {"x": float(ice[0]), "labelTemperature": 0.0}
                data["endMembers"] = ends
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        return
