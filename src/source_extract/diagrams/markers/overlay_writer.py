"""source_extract.diagrams.markers.overlay_writer — Draw working rings on the page crop."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from source_extract.diagrams.markers.marker_plot_config import MarkerPlotConfig
from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.review_mark import ReviewMark
from source_extract.diagrams.markers.review_status import ReviewStatus

STATUS_COLOR = {
    ReviewStatus.AUTO_KEEP: (0, 140, 40),
    ReviewStatus.REVIEW: (200, 90, 0),
    ReviewStatus.DROP: (160, 160, 160),
}


class OverlayWriter:
    """Write overlay.png. Ring colour is working status, not acceptance."""

    def write(
        self,
        page: Image.Image,
        config: MarkerPlotConfig,
        marks: list[ReviewMark],
        path: Path,
    ) -> None:
        crop = page.convert("RGB").crop(config.plot_box)
        draw = ImageDraw.Draw(crop)
        radius = int(MARKER_READ_LIMITS["overlay_ring_px"])
        x0, y0 = config.plot_box[0], config.plot_box[1]
        for mark in marks:
            if mark.status is ReviewStatus.DROP:
                continue
            cx = mark.x_page - x0
            cy = mark.y_page - y0
            color = STATUS_COLOR[mark.status]
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=color, width=2)
        path.parent.mkdir(parents=True, exist_ok=True)
        crop.save(path)
