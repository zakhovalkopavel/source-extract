"""Fill hatch and shade strokes that mark a band between curves."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.constants.figure_review_limits import FIGURE_FILL_COLORS, FIGURE_REVIEW_LIMITS


class FigureHatchFill:
    """Paint a dense field of short strokes and keep long curve components."""

    def apply(
        self,
        rgb: np.ndarray,
        gray: np.ndarray,
        filled: np.ndarray,
        plot_box: tuple[int, int, int, int],
    ) -> None:
        x0, y0, x1, y1 = plot_box
        ink_thr = int(FIGURE_REVIEW_LIMITS["ink_threshold"])
        leftover = ((gray < ink_thr) & (filled == 0)).astype(np.uint8)
        plot = np.zeros(gray.shape, dtype=np.uint8)
        plot[y0:y1, x0:x1] = 1
        leftover = leftover & plot
        count, labels, stats, _ = cv2.connectedComponentsWithStats(leftover, 8)
        keep_span = int(FIGURE_REVIEW_LIMITS["curve_min_span_px"])
        small: list[int] = []
        for index in range(1, count):
            width = int(stats[index, cv2.CC_STAT_WIDTH])
            height = int(stats[index, cv2.CC_STAT_HEIGHT])
            if max(width, height) >= keep_span:
                continue
            small.append(index)
        if len(small) < int(FIGURE_REVIEW_LIMITS["hatch_cluster_min"]):
            return
        xs = [int(stats[index, cv2.CC_STAT_LEFT]) for index in small]
        ys = [int(stats[index, cv2.CC_STAT_TOP]) for index in small]
        rights = [
            int(stats[index, cv2.CC_STAT_LEFT] + stats[index, cv2.CC_STAT_WIDTH])
            for index in small
        ]
        bottoms = [
            int(stats[index, cv2.CC_STAT_TOP] + stats[index, cv2.CC_STAT_HEIGHT])
            for index in small
        ]
        region_w = max(rights) - min(xs)
        region_h = max(bottoms) - min(ys)
        region_min = int(FIGURE_REVIEW_LIMITS["hatch_region_min_px"])
        if region_w < region_min or region_h < region_min:
            return
        for index in small:
            if int(stats[index, cv2.CC_STAT_AREA]) < 2:
                continue
            region = labels == index
            rgb[region] = FIGURE_FILL_COLORS["hatch"]
            filled[region] = 1
