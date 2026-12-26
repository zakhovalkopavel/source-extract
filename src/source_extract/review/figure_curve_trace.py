"""Trace remaining curve ink after isolation, bridging intersection gaps."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS


class FigureCurveTrace:
    """One polyline per remaining curve component."""

    def traces(self, remaining: np.ndarray) -> list[list[tuple[float, float]]]:
        bridge = int(FIGURE_REVIEW_LIMITS["gap_bridge_px"])
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (bridge, bridge))
        closed = cv2.morphologyEx(remaining, cv2.MORPH_CLOSE, kernel)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(closed, 8)
        min_span = int(FIGURE_REVIEW_LIMITS["curve_min_span_px"])
        found: list[list[tuple[float, float]]] = []
        for index in range(1, count):
            width = int(stats[index, cv2.CC_STAT_WIDTH])
            height = int(stats[index, cv2.CC_STAT_HEIGHT])
            if max(width, height) < min_span:
                continue
            ys, xs = np.where(labels == index)
            if xs.size < min_span:
                continue
            found.append(self._polyline(xs, ys, width >= height))
        return self._join([stroke for stroke in found if len(stroke) >= 2])

    def _join(
        self,
        strokes: list[list[tuple[float, float]]],
    ) -> list[list[tuple[float, float]]]:
        bridge = float(FIGURE_REVIEW_LIMITS["gap_bridge_px"])
        merged = [list(stroke) for stroke in strokes]
        changed = True
        while changed:
            changed = False
            next_strokes: list[list[tuple[float, float]]] = []
            used = [False] * len(merged)
            for i, left in enumerate(merged):
                if used[i]:
                    continue
                current = list(left)
                used[i] = True
                for j, right in enumerate(merged):
                    if used[j]:
                        continue
                    joined = self._maybe_join(current, right, bridge)
                    if joined is None:
                        continue
                    current = joined
                    used[j] = True
                    changed = True
                next_strokes.append(current)
            merged = next_strokes
        return merged

    def _maybe_join(
        self,
        left: list[tuple[float, float]],
        right: list[tuple[float, float]],
        bridge: float,
    ) -> list[tuple[float, float]] | None:
        pairs = (
            (left[-1], right[0], left, right),
            (left[-1], right[-1], left, list(reversed(right))),
            (left[0], right[0], list(reversed(left)), right),
            (left[0], right[-1], list(reversed(left)), list(reversed(right))),
        )
        for start, end, first, second in pairs:
            if ((start[0] - end[0]) ** 2 + (start[1] - end[1]) ** 2) ** 0.5 <= bridge:
                return [*first, *second]
        return None

    def _polyline(
        self,
        xs: np.ndarray,
        ys: np.ndarray,
        along_x: bool,
    ) -> list[tuple[float, float]]:
        points: list[tuple[float, float]] = []
        if along_x:
            for x in range(int(xs.min()), int(xs.max()) + 1):
                column = ys[xs == x]
                if column.size == 0:
                    continue
                points.append((float(x), float(np.median(column))))
            return points
        for y in range(int(ys.min()), int(ys.max()) + 1):
            row = xs[ys == y]
            if row.size == 0:
                continue
            points.append((float(np.median(row)), float(y)))
        return points
