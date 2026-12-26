"""source_extract.diagrams.markers.marker_scorer — Classify detector peaks as working review marks."""

from __future__ import annotations

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.plot_axis import PlotAxis
from source_extract.diagrams.markers.marker_candidate import MarkerCandidate
from source_extract.diagrams.markers.marker_shape import MarkerShape
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.review_mark import ReviewMark
from source_extract.diagrams.markers.review_status import ReviewStatus


class MarkerScorer:
    """Score isolation and series uniqueness. Auto-keep is not overlay acceptance."""

    def score(
        self,
        candidates: list[MarkerCandidate],
        config: MarkerPlotConfig,
        legend_ink: dict[str, float],
    ) -> list[ReviewMark]:
        x_axis = PlotAxis(config.x_ticks, config.log_x)
        y_axis = PlotAxis(config.y_ticks, config.log_y)
        shapes = {series.series_id: series.shape for series in config.series}
        winners = self._series_winners(candidates)
        marks: list[ReviewMark] = []
        for candidate in winners:
            gap = self._series_gap(candidate, candidates)
            isolation = self._isolation(candidate, winners)
            status, reason = self._status(
                candidate,
                gap,
                isolation,
                legend_ink,
                shapes.get(candidate.series_id, MarkerShape.OTHER),
            )
            marks.append(
                ReviewMark(
                    series_id=candidate.series_id,
                    x_page=candidate.x_page,
                    y_page=candidate.y_page,
                    x_value=x_axis.value_at(candidate.x_page),
                    y_value=y_axis.value_at(candidate.y_page),
                    x_uncertainty=x_axis.uncertainty(candidate.x_page),
                    y_uncertainty=y_axis.uncertainty(candidate.y_page),
                    match_score=candidate.match_score,
                    series_gap=gap,
                    isolation_px=isolation,
                    status=status,
                    reason=reason,
                )
            )
        return marks

    def _series_winners(self, candidates: list[MarkerCandidate]) -> list[MarkerCandidate]:
        conflict = float(MARKER_READ_LIMITS["conflict_px"])
        ordered = sorted(candidates, key=lambda item: item.match_score, reverse=True)
        winners: list[MarkerCandidate] = []
        for candidate in ordered:
            if any(
                (candidate.x_page - other.x_page) ** 2
                + (candidate.y_page - other.y_page) ** 2
                <= conflict * conflict
                for other in winners
            ):
                continue
            winners.append(candidate)
        return winners

    def _series_gap(
        self,
        candidate: MarkerCandidate,
        candidates: list[MarkerCandidate],
    ) -> float:
        conflict = float(MARKER_READ_LIMITS["conflict_px"])
        rivals = [
            other.match_score
            for other in candidates
            if other.series_id != candidate.series_id
            and (candidate.x_page - other.x_page) ** 2
            + (candidate.y_page - other.y_page) ** 2
            <= conflict * conflict
        ]
        if not rivals:
            return candidate.match_score
        return candidate.match_score - max(rivals)

    def _isolation(
        self,
        candidate: MarkerCandidate,
        winners: list[MarkerCandidate],
    ) -> float:
        distances = [
            (
                (candidate.x_page - other.x_page) ** 2
                + (candidate.y_page - other.y_page) ** 2
            )
            ** 0.5
            for other in winners
            if other is not candidate
        ]
        if not distances:
            return 1.0e6
        return min(distances)

    def _status(
        self,
        candidate: MarkerCandidate,
        gap: float,
        isolation: float,
        legend_ink: dict[str, float],
        shape: MarkerShape,
    ) -> tuple[ReviewStatus, str]:
        match_min = float(MARKER_READ_LIMITS["match_min"])
        auto_match = float(MARKER_READ_LIMITS["auto_match"])
        series_gap = float(MARKER_READ_LIMITS["series_gap"])
        isolation_px = float(MARKER_READ_LIMITS["isolation_px"])
        ink_tol = float(MARKER_READ_LIMITS["ink_fraction_tol"])
        expected = legend_ink.get(candidate.series_id, candidate.ink_fraction)
        ink_delta = abs(candidate.ink_fraction - expected)
        if candidate.match_score < match_min:
            if (
                shape
                in (
                    MarkerShape.OPEN_CIRCLE,
                    MarkerShape.OPEN_TRIANGLE,
                    MarkerShape.OPEN_INVERTED_TRIANGLE,
                )
                and candidate.shape_ok
                and candidate.match_score < match_min
            ):
                return ReviewStatus.REVIEW, "open marker shape below the template score"
            return ReviewStatus.DROP, "match below the working minimum"
        if not candidate.shape_ok:
            return ReviewStatus.DROP, "plus arms are missing or belong to a grid crossing"
        if (
            shape is not MarkerShape.PLUS
            and candidate.cleaned_ink_ratio < float(MARKER_READ_LIMITS["cleaned_ink_ratio_min"])
        ):
            return ReviewStatus.REVIEW, "too little marker ink remains after grid suppression"
        if ink_delta > ink_tol:
            return ReviewStatus.REVIEW, "ink fraction differs from the legend marker"
        if gap < series_gap:
            return ReviewStatus.REVIEW, "two series match the same neighbourhood"
        if isolation < isolation_px:
            return ReviewStatus.REVIEW, "another mark sits inside the isolation radius"
        if candidate.match_score < auto_match:
            return ReviewStatus.REVIEW, "match is usable but below the auto-keep score"
        return ReviewStatus.AUTO_KEEP, "isolated high-score match"
