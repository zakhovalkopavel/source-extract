"""Auto-seed printed curves and fit curves through marker series."""

from __future__ import annotations

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS
from source_extract.diagrams.markers.curve_stroke_style import CurveStrokeStyle
from source_extract.review.figure_curve_fit import FigureCurveFit
from source_extract.review.figure_curve_isolate import FigureCurveIsolate
from source_extract.review.figure_curve_style_reader import FigureCurveStyleReader
from source_extract.review.figure_curve_trace import FigureCurveTrace


class FigureCurveSeeder:
    """Build working curves from remaining ink or from series marks."""

    def auto(self, figure_id: str, marks: list[dict], existing: list[dict]) -> list[dict]:
        remaining, _preview = FigureCurveIsolate().isolate(figure_id, marks)
        strokes = FigureCurveTrace().traces(remaining)
        reader = FigureCurveStyleReader()
        fit = FigureCurveFit()
        curves = list(existing)
        next_index = self._next_index(curves)
        for stroke in strokes:
            style = reader.style(remaining, stroke)
            curves.append(
                fit.build(
                    figure_id,
                    stroke,
                    f"c{next_index}",
                    None,
                    style,
                    "auto",
                )
            )
            next_index += 1
        return curves

    def fit_series(
        self,
        figure_id: str,
        marks: list[dict],
        series_ids: list[str],
        existing: list[dict],
    ) -> list[dict]:
        curves = [
            curve
            for curve in existing
            if curve.get("source") != "series-fit" or curve.get("series") not in series_ids
        ]
        next_index = self._next_index(curves)
        step = float(FIGURE_REVIEW_LIMITS["series_fit_step_px"])
        fit = FigureCurveFit()
        for series_id in series_ids:
            series_marks = [mark for mark in marks if str(mark.get("series")) == series_id]
            series_marks.sort(key=lambda mark: float(mark["xPage"]))
            if len(series_marks) < 2:
                continue
            stroke = self._stroke(series_marks, step)
            curves.append(
                fit.build(
                    figure_id,
                    stroke,
                    f"c{next_index}",
                    series_id,
                    CurveStrokeStyle.SOLID.value,
                    "series-fit",
                )
            )
            next_index += 1
        return curves

    def manual(
        self,
        figure_id: str,
        waypoints: list[list[float]],
        series_id: str | None,
        style: str,
        existing: list[dict],
    ) -> list[dict]:
        if len(waypoints) < 2:
            raise ValueError("Need at least 2 waypoints to seed a curve")
        stroke = [(float(point[0]), float(point[1])) for point in waypoints]
        curves = list(existing)
        curve = FigureCurveFit().build(
            figure_id,
            stroke,
            f"c{self._next_index(curves)}",
            series_id,
            style,
            "manual",
        )
        curves.append(curve)
        return curves

    def _stroke(self, marks: list[dict], step: float) -> list[tuple[float, float]]:
        stroke: list[tuple[float, float]] = []
        for left, right in zip(marks, marks[1:]):
            x0 = float(left["xPage"])
            y0 = float(left["yPage"])
            x1 = float(right["xPage"])
            y1 = float(right["yPage"])
            span = max(abs(x1 - x0), abs(y1 - y0), 1.0)
            count = max(1, int(span / step))
            for index in range(count):
                t = index / count
                stroke.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        last = marks[-1]
        stroke.append((float(last["xPage"]), float(last["yPage"])))
        return stroke

    def _next_index(self, curves: list[dict]) -> int:
        used = {str(curve.get("id")) for curve in curves}
        index = 0
        while f"c{index}" in used:
            index += 1
        return index
