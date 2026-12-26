"""source_extract.diagrams.markers.marker_read_limits — Named limits for marker detection."""

from __future__ import annotations

MARKER_READ_LIMITS: dict[str, float | int] = {
    "ink_threshold": 140,
    "match_min": 0.48,
    "auto_match": 0.60,
    "series_gap": 0.05,
    "isolation_px": 11.0,
    "nms_px": 8.0,
    "conflict_px": 7.0,
    "refine_radius_px": 3,
    "review_crop_half_px": 16,
    "review_scale": 4,
    "review_sheet_cols": 8,
    "overlay_ring_px": 6,
    "uncertainty_px": 2.0,
    "ink_fraction_tol": 0.28,
    "grid_run_px": 28,
    "cleaned_ink_ratio_min": 0.45,
    "plus_arm_min_px": 4,
    "plus_on_grid_arm_min_px": 8,
    "plus_arm_max_px": 36,
    "plus_grid_gap_px": 2,
    "plus_span_limit_px": 50,
}
