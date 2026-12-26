"""Classify a traced stroke as solid, dashed, dotted, or dash-dot."""

from __future__ import annotations

import numpy as np

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS
from source_extract.diagrams.markers.curve_stroke_style import CurveStrokeStyle


class FigureCurveStyleReader:
    """Read ink runs and gaps along one isolated stroke."""

    def style(
        self,
        remaining: np.ndarray,
        stroke: list[tuple[float, float]],
    ) -> str:
        if len(stroke) < 2:
            return CurveStrokeStyle.UNKNOWN.value
        radius = int(FIGURE_REVIEW_LIMITS["style_radius_px"])
        samples = [self._ink(remaining, x, y, radius) for x, y in stroke]
        duty = float(sum(samples)) / float(len(samples))
        if duty >= float(FIGURE_REVIEW_LIMITS["solid_duty_min"]):
            return CurveStrokeStyle.SOLID.value
        ink_runs, gap_runs = self._runs(samples)
        if not ink_runs:
            return CurveStrokeStyle.UNKNOWN.value
        median_ink = float(np.median(ink_runs))
        median_gap = float(np.median(gap_runs)) if gap_runs else 0.0
        if median_ink <= float(FIGURE_REVIEW_LIMITS["dotted_ink_max_px"]):
            return CurveStrokeStyle.DOTTED.value
        if self._dash_dot(ink_runs):
            return CurveStrokeStyle.DASH_DOT.value
        if median_gap >= float(FIGURE_REVIEW_LIMITS["dash_gap_min_px"]):
            return CurveStrokeStyle.DASHED.value
        return CurveStrokeStyle.SOLID.value

    def _ink(self, remaining: np.ndarray, x: float, y: float, radius: int) -> bool:
        x0 = max(0, int(round(x)) - radius)
        y0 = max(0, int(round(y)) - radius)
        x1 = min(remaining.shape[1], int(round(x)) + radius + 1)
        y1 = min(remaining.shape[0], int(round(y)) + radius + 1)
        return bool(remaining[y0:y1, x0:x1].any())

    def _runs(self, samples: list[bool]) -> tuple[list[int], list[int]]:
        ink_runs: list[int] = []
        gap_runs: list[int] = []
        current = samples[0]
        length = 1
        for sample in samples[1:]:
            if sample == current:
                length += 1
                continue
            (ink_runs if current else gap_runs).append(length)
            current = sample
            length = 1
        (ink_runs if current else gap_runs).append(length)
        return ink_runs, gap_runs

    def _dash_dot(self, ink_runs: list[int]) -> bool:
        if len(ink_runs) < 4:
            return False
        long_cut = float(np.median(ink_runs))
        longs = sum(1 for run in ink_runs if run > long_cut)
        shorts = sum(1 for run in ink_runs if run <= long_cut)
        return longs >= 2 and shorts >= 2
