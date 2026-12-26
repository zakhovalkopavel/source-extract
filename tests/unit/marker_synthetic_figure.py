"""Draw a synthetic marker plot for detector tests."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def write_synthetic_page(path: Path) -> dict:
    image = Image.new("L", (260, 220), 255)
    draw = ImageDraw.Draw(image)
    for x in range(30, 191, 20):
        draw.line((x, 30, x, 180), fill=190)
    for y in range(30, 181, 20):
        draw.line((30, y, 190, y), fill=190)
    draw.rectangle((30, 30, 190, 180), outline=0)
    draw.line((50, 140, 62, 140), fill=0, width=2)
    draw.line((56, 134, 56, 146), fill=0, width=2)
    draw.ellipse((88, 98, 104, 114), outline=0, width=2)
    draw.ellipse((130, 60, 146, 76), fill=0)
    draw.line((210, 40, 222, 40), fill=0, width=2)
    draw.line((216, 34, 216, 46), fill=0, width=2)
    draw.ellipse((208, 70, 224, 86), outline=0, width=2)
    draw.ellipse((208, 100, 224, 116), fill=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return {
        "id": "synthetic-fig",
        "ref": "synthetic-source",
        "pageImage": str(path),
        "plotBox": [20, 20, 200, 190],
        "series": [
            {"id": "1", "shape": "plus", "legendBox": [208, 32, 224, 48]},
            {"id": "2", "shape": "open_circle", "legendBox": [206, 68, 226, 88]},
            {"id": "3", "shape": "filled_circle", "legendBox": [206, 98, 226, 118]},
        ],
        "xTicks": [[30.0, 0.1], [190.0, 10.0]],
        "yTicks": [[30.0, 100.0], [180.0, 10.0]],
        "xName": "x",
        "yName": "y",
        "logX": True,
        "logY": True,
    }
