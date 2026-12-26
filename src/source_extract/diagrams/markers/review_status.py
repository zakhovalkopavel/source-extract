"""source_extract.diagrams.markers.review_status — Working status of one detector mark."""

from __future__ import annotations

from enum import Enum


class ReviewStatus(str, Enum):
    """Working classification. None of these values is overlay acceptance."""

    AUTO_KEEP = "auto_keep"
    REVIEW = "review"
    DROP = "drop"
