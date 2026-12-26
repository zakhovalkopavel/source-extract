"""source_extract.diagrams.markers.review_sheet_writer — Contact sheet of marks that need overlay review."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from source_extract.diagrams.markers.marker_read_limits import MARKER_READ_LIMITS
from source_extract.diagrams.markers.review_mark import ReviewMark
from source_extract.diagrams.markers.review_status import ReviewStatus

FONT_PATH = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


class ReviewSheetWriter:
    """Write review-sheet.png with one fine crop per doubtful mark."""

    def write(self, page: Image.Image, marks: list[ReviewMark], path: Path) -> None:
        review = [mark for mark in marks if mark.status is ReviewStatus.REVIEW]
        half = int(MARKER_READ_LIMITS["review_crop_half_px"])
        scale = int(MARKER_READ_LIMITS["review_scale"])
        cols = int(MARKER_READ_LIMITS["review_sheet_cols"])
        tile = half * 2 * scale
        label_h = 18
        rows = max(1, (len(review) + cols - 1) // cols)
        sheet = Image.new("RGB", (cols * tile, rows * (tile + label_h)), (255, 255, 255))
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.truetype(str(FONT_PATH), 12) if FONT_PATH.exists() else ImageFont.load_default()
        rgb = page.convert("RGB")
        for index, mark in enumerate(review):
            col = index % cols
            row = index // cols
            left = col * tile
            top = row * (tile + label_h)
            box = (
                int(round(mark.x_page)) - half,
                int(round(mark.y_page)) - half,
                int(round(mark.x_page)) + half,
                int(round(mark.y_page)) + half,
            )
            crop = rgb.crop(box).resize((tile, tile), Image.Resampling.NEAREST)
            sheet.paste(crop, (left, top + label_h))
            cx = left + (mark.x_page - box[0] + 0.5) * scale
            cy = top + label_h + (mark.y_page - box[1] + 0.5) * scale
            draw.line((cx - 6, cy, cx + 6, cy), fill=(220, 0, 0), width=1)
            draw.line((cx, cy - 6, cx, cy + 6), fill=(220, 0, 0), width=1)
            draw.text(
                (left + 2, top + 2),
                f"{index + 1} s{mark.series_id} {mark.match_score:.2f}",
                fill=(0, 0, 0),
                font=font,
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(path)
