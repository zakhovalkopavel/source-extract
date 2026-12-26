"""source_extract.diagrams.markers.review_mark — One working detector mark after scoring."""

from __future__ import annotations

from dataclasses import dataclass

from source_extract.diagrams.markers.review_status import ReviewStatus


@dataclass(frozen=True)
class ReviewMark:
    """Working mark. Status is not overlay acceptance."""

    series_id: str
    x_page: float
    y_page: float
    x_value: float
    y_value: float
    x_uncertainty: float
    y_uncertainty: float
    match_score: float
    series_gap: float
    isolation_px: float
    status: ReviewStatus
    reason: str

    def to_dict(self) -> dict[str, float | str]:
        return {
            "series": self.series_id,
            "xPage": self.x_page,
            "yPage": self.y_page,
            "xValue": self.x_value,
            "yValue": self.y_value,
            "xUncertainty": self.x_uncertainty,
            "yUncertainty": self.y_uncertainty,
            "matchScore": self.match_score,
            "seriesGap": self.series_gap,
            "isolationPx": self.isolation_px,
            "status": self.status.value,
            "reason": self.reason,
        }
