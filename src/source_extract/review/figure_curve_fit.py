"""Piecewise anchors for one figure curve stroke."""

from __future__ import annotations

from source_extract.diagrams.tracing.critical_point_finder import find_critical_points
from source_extract.review.figure_calibrator import FigureCalibrator


class FigureCurveFit:
    """Keep ends, corners, and inflections, then calibrate every vertex."""

    def build(
        self,
        figure_id: str,
        stroke: list[tuple[float, float]],
        curve_id: str,
        series_id: str | None,
        style: str,
        source: str,
    ) -> dict:
        if len(stroke) < 2:
            raise ValueError("a curve needs at least two points")
        indices = find_critical_points(stroke)
        anchors = [stroke[index] for index in indices] if indices else [stroke[0], stroke[-1]]
        if anchors[0] != stroke[0]:
            anchors = [stroke[0], *anchors]
        if anchors[-1] != stroke[-1]:
            anchors = [*anchors, stroke[-1]]
        calibrator = FigureCalibrator()
        points = [
            calibrator.apply(figure_id, {"xPage": float(x), "yPage": float(y)})
            for x, y in stroke
        ]
        anchor_points = [
            calibrator.apply(figure_id, {"xPage": float(x), "yPage": float(y)})
            for x, y in anchors
        ]
        return {
            "id": curve_id,
            "series": series_id,
            "style": style,
            "source": source,
            "points": points,
            "anchors": anchor_points,
        }
