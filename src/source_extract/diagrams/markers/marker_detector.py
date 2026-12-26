"""source_extract.diagrams.markers.marker_detector — Template-match legend markers on the plot."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.grid_suppressor import GridSuppressor
from source_extract.diagrams.markers.legend_template import LegendTemplate
from source_extract.diagrams.markers.marker_candidate import MarkerCandidate
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.plus_arm_check import PlusArmCheck


class MarkerDetector:
    """Find marker centres by matching each legend template inside the plot box."""

    def __init__(self) -> None:
        self._grid = GridSuppressor()
        self._plus = PlusArmCheck()

    def detect(self, gray: np.ndarray, config: MarkerPlotConfig) -> list[MarkerCandidate]:
        templates = [LegendTemplate(series, gray) for series in config.series]
        cleaned = self._grid.suppress(gray, config.plot_box)
        peaks: list[MarkerCandidate] = []
        for template in templates:
            peaks.extend(self._peaks_for_template(cleaned, gray, config, template))
        return self._suppress(peaks)

    def _peaks_for_template(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        template: LegendTemplate,
    ) -> list[MarkerCandidate]:
        x0, y0, x1, y1 = config.plot_box
        plot = cleaned[y0:y1, x0:x1].astype(np.float32)
        templ = template.image
        if plot.shape[0] < templ.shape[0] or plot.shape[1] < templ.shape[1]:
            return []
        scores = cv2.matchTemplate(plot, templ, cv2.TM_CCOEFF_NORMED)
        match_min = float(MARKER_READ_LIMITS["match_min"])
        nms = float(MARKER_READ_LIMITS["nms_px"])
        radius = int(MARKER_READ_LIMITS["refine_radius_px"])
        found: list[MarkerCandidate] = []
        work = scores.copy()
        while True:
            _, max_score, _, max_loc = cv2.minMaxLoc(work)
            if max_score < match_min:
                break
            px, py = max_loc
            refined_x, refined_y, refined_score = self._refine(scores, px, py, radius)
            x_page = x0 + refined_x + template.half_w
            y_page = y0 + refined_y + template.half_h
            if self._inside_legend(config, x_page, y_page):
                self._blank(work, px, py, nms)
                continue
            ink_fraction = self._ink_fraction(gray, x_page, y_page, templ.shape)
            cleaned_ink_ratio = self._cleaned_ink_ratio(
                cleaned, templ, x_page, y_page
            )
            shape_ok = True
            if template.series.shape is MarkerShape.PLUS:
                shape_ok = self._plus.accepts(gray, x_page, y_page)
            found.append(
                MarkerCandidate(
                    series_id=template.series.series_id,
                    x_page=float(x_page),
                    y_page=float(y_page),
                    match_score=float(refined_score),
                    ink_fraction=ink_fraction,
                    cleaned_ink_ratio=cleaned_ink_ratio,
                    shape_ok=shape_ok,
                )
            )
            self._blank(work, px, py, nms)
        return found

    def _refine(
        self,
        scores: np.ndarray,
        px: int,
        py: int,
        radius: int,
    ) -> tuple[int, int, float]:
        y0 = max(0, py - radius)
        x0 = max(0, px - radius)
        y1 = min(scores.shape[0], py + radius + 1)
        x1 = min(scores.shape[1], px + radius + 1)
        window = scores[y0:y1, x0:x1]
        _, max_score, _, max_loc = cv2.minMaxLoc(window)
        return x0 + max_loc[0], y0 + max_loc[1], float(max_score)

    def _blank(self, scores: np.ndarray, px: int, py: int, radius: float) -> None:
        r = int(radius)
        y0 = max(0, py - r)
        x0 = max(0, px - r)
        y1 = min(scores.shape[0], py + r + 1)
        x1 = min(scores.shape[1], px + r + 1)
        scores[y0:y1, x0:x1] = -1.0

    def _inside_legend(self, config: MarkerPlotConfig, x_page: float, y_page: float) -> bool:
        for series in config.series:
            x0, y0, x1, y1 = series.legend_box
            if x0 <= x_page <= x1 and y0 <= y_page <= y1:
                return True
        return False

    def _ink_fraction(
        self,
        gray: np.ndarray,
        x_page: float,
        y_page: float,
        shape: tuple[int, ...],
    ) -> float:
        half_h = shape[0] / 2.0
        half_w = shape[1] / 2.0
        y0 = max(0, int(round(y_page - half_h)))
        x0 = max(0, int(round(x_page - half_w)))
        y1 = min(gray.shape[0], int(round(y_page + half_h)))
        x1 = min(gray.shape[1], int(round(x_page + half_w)))
        patch = gray[y0:y1, x0:x1]
        if patch.size == 0:
            return 0.0
        threshold = float(MARKER_READ_LIMITS["ink_threshold"])
        return float((patch < threshold).mean())

    def _cleaned_ink_ratio(
        self,
        cleaned: np.ndarray,
        templ: np.ndarray,
        x_page: float,
        y_page: float,
    ) -> float:
        threshold = float(MARKER_READ_LIMITS["ink_threshold"])
        templ_ink = int((templ < threshold).sum())
        if templ_ink == 0:
            return 0.0
        half_h = templ.shape[0] / 2.0
        half_w = templ.shape[1] / 2.0
        y0 = max(0, int(round(y_page - half_h)))
        x0 = max(0, int(round(x_page - half_w)))
        y1 = min(cleaned.shape[0], y0 + templ.shape[0])
        x1 = min(cleaned.shape[1], x0 + templ.shape[1])
        patch = cleaned[y0:y1, x0:x1]
        return float((patch < threshold).sum()) / float(templ_ink)

    def _suppress(self, peaks: list[MarkerCandidate]) -> list[MarkerCandidate]:
        ordered = sorted(peaks, key=lambda item: item.match_score, reverse=True)
        kept: list[MarkerCandidate] = []
        nms = float(MARKER_READ_LIMITS["nms_px"])
        for peak in ordered:
            if any(
                peak.series_id == other.series_id
                and (peak.x_page - other.x_page) ** 2 + (peak.y_page - other.y_page) ** 2
                <= nms * nms
                for other in kept
            ):
                continue
            kept.append(peak)
        return kept
