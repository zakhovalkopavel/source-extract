"""Named limits and fill colours for marker-plot review and curve isolation."""

from __future__ import annotations

FIGURE_REVIEW_LIMITS: dict[str, float | int] = {
    "marker_fill_radius_px": 9,
    "axis_band_px": 5,
    "hatch_max_run_px": 11,
    "hatch_min_area": 18,
    "hatch_cluster_min": 8,
    "hatch_region_min_px": 16,
    "curve_min_span_px": 28,
    "gap_bridge_px": 14,
    "style_radius_px": 2,
    "solid_duty_min": 0.84,
    "dotted_ink_max_px": 5,
    "dash_gap_min_px": 3,
    "series_fit_step_px": 6,
    "undo_limit": 50,
    "ink_threshold": 140,
    "stored_value_digits": 4,
    "stored_uncertainty_digits": 2,
    "stored_pixel_digits": 2,
}

FIGURE_FILL_COLORS: dict[str, tuple[int, int, int]] = {
    "grid": (0, 190, 255),
    "axis": (255, 0, 170),
    "hatch": (210, 190, 0),
}

FIGURE_SERIES_FILL_COLORS: tuple[tuple[int, int, int], ...] = (
    (228, 26, 28),
    (55, 126, 184),
    (77, 175, 74),
    (152, 78, 163),
    (255, 127, 0),
    (166, 86, 40),
    (247, 129, 191),
    (0, 168, 198),
)
