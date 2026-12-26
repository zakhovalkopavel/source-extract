"""source_extract.diagrams.markers.marker_detector — Find legend markers on the plot."""

from __future__ import annotations

import cv2
import numpy as np

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.grid_suppressor import GridSuppressor
from source_extract.diagrams.markers.legend_template import LegendTemplate
from source_extract.diagrams.markers.marker_candidate import MarkerCandidate
from source_extract.diagrams.markers.marker_centre_snap import MarkerCentreSnap
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.marker_shape_check import MarkerShapeCheck
from source_extract.diagrams.markers.marker_ink import MarkerInk
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.open_circle_finder import OpenCircleFinder
from source_extract.diagrams.markers.open_hole_classifier import OpenHoleClassifier
from source_extract.diagrams.markers.plus_arm_check import PlusArmCheck


class MarkerDetector:
    """Find marker centres by template match and open-circle rings."""

    def __init__(self) -> None:
        self._grid = GridSuppressor()
        self._plus = PlusArmCheck()
        self._circles = OpenCircleFinder()
        self._snap = MarkerCentreSnap()
        self._shape = MarkerShapeCheck()
        self._ink = MarkerInk()
        self._holes = OpenHoleClassifier()

    def detect(self, gray: np.ndarray, config: MarkerPlotConfig) -> list[MarkerCandidate]:
        templates = [LegendTemplate(series, gray) for series in config.series]
        cleaned = self._grid.suppress(gray, config.plot_box)
        peaks: list[MarkerCandidate] = []
        for template in templates:
            peaks.extend(self._peaks_for_template(cleaned, gray, config, template))
        peaks.extend(self._open_circle_peaks(cleaned, gray, config, templates))
        snapped = [self._snap_candidate(cleaned, gray, config, item) for item in peaks]
        kept = [item for item in snapped if item is not None]
        return self._suppress(kept)

    def _peaks_for_template(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        template: LegendTemplate,
    ) -> list[MarkerCandidate]:
        x0, y0, x1, y1 = config.plot_box
        plot = (255.0 - cleaned[y0:y1, x0:x1]).astype(np.float32)
        templ = (255.0 - template.image).astype(np.float32)
        if plot.shape[0] < templ.shape[0] or plot.shape[1] < templ.shape[1]:
            return []
        scores = cv2.matchTemplate(plot, templ, cv2.TM_CCOEFF_NORMED)
        match_min = float(MARKER_READ_LIMITS["peak_min"])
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
            candidate = self._candidate(
                cleaned,
                gray,
                template,
                x_page,
                y_page,
                float(refined_score),
            )
            if candidate is not None:
                found.append(candidate)
            self._blank(work, px, py, nms)
        return found

    def _open_circle_peaks(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        templates: list[LegendTemplate],
    ) -> list[MarkerCandidate]:
        open_templates = [
            template
            for template in templates
            if template.series.shape is MarkerShape.OPEN_CIRCLE
        ]
        if not open_templates:
            return []
        found: list[MarkerCandidate] = []
        for x_page, y_page, ring_radius in self._circles.find(cleaned, config.plot_box):
            if self._inside_legend(config, x_page, y_page):
                continue
            best = max(
                open_templates,
                key=lambda template: template.score_at(cleaned, x_page, y_page),
            )
            score = best.score_at(cleaned, x_page, y_page)
            if score < float(MARKER_READ_LIMITS["peak_min"]) and not self._circles.round_ring(
                cleaned, x_page, y_page, ring_radius
            ):
                continue
            candidate = self._candidate(
                cleaned,
                gray,
                best,
                x_page,
                y_page,
                score,
            )
            if candidate is not None:
                found.append(candidate)
        return found

    def _snap_candidate(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        candidate: MarkerCandidate,
    ) -> MarkerCandidate | None:
        shape = self._shape_of(config, candidate.series_id)
        radius = int(MARKER_READ_LIMITS["open_circle_default_radius_px"])
        template = self._template_image(gray, config, candidate.series_id)
        x_page, y_page = self._snap.snap(
            cleaned, shape, candidate.x_page, candidate.y_page, radius, template
        )
        series_id = candidate.series_id
        if shape in (
            MarkerShape.OPEN_CIRCLE,
            MarkerShape.OPEN_TRIANGLE,
            MarkerShape.OPEN_INVERTED_TRIANGLE,
        ):
            hole_centre = self._holes.centre(cleaned, x_page, y_page)
            if hole_centre is not None:
                x_page, y_page = hole_centre
            x_page, y_page = self._holes.recentre_cover(cleaned, x_page, y_page)
            circle_id = self._open_circle_series(config)
            triangle = shape in (MarkerShape.OPEN_TRIANGLE, MarkerShape.OPEN_INVERTED_TRIANGLE)
            if circle_id is not None and triangle and self._holes.looks_round(cleaned, x_page, y_page):
                series_id = circle_id
                shape = MarkerShape.OPEN_CIRCLE
        if not self._shape.accepts(
            cleaned, gray, shape, x_page, y_page, radius, template
        ):
            return None
        if (
            shape is MarkerShape.OPEN_CIRCLE
            and candidate.match_score < float(MARKER_READ_LIMITS["match_min"])
            and not self._circles.round_any(cleaned, x_page, y_page)
            and not self._circles.radial_ok(cleaned, x_page, y_page)
        ):
            return None
        if (
            shape is MarkerShape.OPEN_CIRCLE
            and candidate.match_score < float(MARKER_READ_LIMITS["match_min"])
            and self._rival_beats(cleaned, gray, config, series_id, x_page, y_page)
        ):
            return None
        if self._inside_legend(config, x_page, y_page):
            return None
        return MarkerCandidate(
            series_id=series_id,
            x_page=x_page,
            y_page=y_page,
            match_score=candidate.match_score,
            ink_fraction=self._ink.fraction(gray, x_page, y_page, (radius * 2, radius * 2)),
            cleaned_ink_ratio=candidate.cleaned_ink_ratio,
            shape_ok=True,
        )

    def _candidate(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        template: LegendTemplate,
        x_page: float,
        y_page: float,
        score: float,
    ) -> MarkerCandidate | None:
        ink_fraction = self._ink.fraction(gray, x_page, y_page, template.image.shape)
        cleaned_ink_ratio = self._ink.cleaned_ratio(
            cleaned, template.image, x_page, y_page
        )
        shape_ok = True
        if template.series.shape is MarkerShape.PLUS:
            shape_ok = self._plus.accepts(gray, x_page, y_page)
        return MarkerCandidate(
            series_id=template.series.series_id,
            x_page=float(x_page),
            y_page=float(y_page),
            match_score=float(score),
            ink_fraction=ink_fraction,
            cleaned_ink_ratio=cleaned_ink_ratio,
            shape_ok=shape_ok,
        )

    def _rival_beats(
        self,
        cleaned: np.ndarray,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        series_id: str,
        x_page: float,
        y_page: float,
    ) -> bool:
        own = 0.0
        rival = 0.0
        for series in config.series:
            score = LegendTemplate(series, gray).score_at(cleaned, x_page, y_page)
            if series.series_id == series_id:
                own = score
            else:
                rival = max(rival, score)
        return rival > own

    def _template_image(
        self,
        gray: np.ndarray,
        config: MarkerPlotConfig,
        series_id: str,
    ) -> np.ndarray | None:
        for series in config.series:
            if series.series_id == series_id:
                return LegendTemplate(series, gray).image
        return None

    def _open_circle_series(self, config: MarkerPlotConfig) -> str | None:
        ids = [series.series_id for series in config.series if series.shape is MarkerShape.OPEN_CIRCLE]
        return ids[0] if len(ids) == 1 else None

    def _shape_of(self, config: MarkerPlotConfig, series_id: str) -> MarkerShape:
        for series in config.series:
            if series.series_id == series_id:
                return series.shape
        return MarkerShape.OTHER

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
        if not config.skip_template_boxes:
            return False
        pad = int(MARKER_READ_LIMITS["template_skip_pad_px"])
        for series in config.series:
            x0, y0, x1, y1 = series.legend_box
            if x0 - pad <= x_page <= x1 + pad and y0 - pad <= y_page <= y1 + pad:
                return True
        return False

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
