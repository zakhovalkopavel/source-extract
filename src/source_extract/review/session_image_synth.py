"""Synthetic frames, page renders, clean crops, and PNG meta read."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from source_extract.review import review_paths as RP
from source_extract.review.barycentric import corners_from_calibration
from source_extract.review.binary_axes import axes_from_digitization
from source_extract.review.diagram_page_store import DiagramPageStore


def _read_image_meta(png: Path) -> dict[str, Any]:
    with Image.open(png) as im:
        origin_raw = im.text.get("pageOrigin", "0,0")
        parts = [int(float(p.strip())) for p in origin_raw.split(",")]
        origin = (parts[0], parts[1]) if len(parts) == 2 else (0, 0)
        return {
            "path": str(png),
            "width": im.width,
            "height": im.height,
            "pageOrigin": list(origin),
            "synthetic": False,
        }


def _triangle_page_bbox(
    draft: dict[str, Any],
    margin: int = 80,
) -> tuple[int, int, int, int, list[tuple[float, float]], list[str]]:
    """Page-space AABB around the calibrated ternary triangle."""
    components = list(draft["components"])
    calibration = draft["digitization"]["calibration"]
    corners = corners_from_calibration(components, calibration)
    xs = [c[0] for c in corners]
    ys = [c[1] for c in corners]
    x0 = int(min(xs) - margin)
    y0 = int(min(ys) - margin)
    x1 = int(max(xs) + margin)
    y1 = int(max(ys) + margin)
    return x0, y0, x1, y1, corners, components


def _synthetic_triangle_image(draft: dict[str, Any], dest: Path, margin: int = 80) -> dict[str, Any]:
    """Build a blank canvas around the calibrated triangle when no scan crop exists."""
    from PIL import ImageDraw
    from PIL.PngImagePlugin import PngInfo

    x0, y0, x1, y1, corners, components = _triangle_page_bbox(draft, margin=margin)
    w, h = max(x1 - x0, 100), max(y1 - y0, 100)
    img = Image.new("RGB", (w, h), (236, 236, 236))
    draw = ImageDraw.Draw(img)
    tri = [(c[0] - x0, c[1] - y0) for c in corners]
    draw.line([tri[0], tri[1], tri[2], tri[0]], fill=(40, 40, 40), width=2)
    for (px, py), name in zip(tri, components):
        draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(0, 140, 90))
        draw.text((px + 6, py - 6), name, fill=(20, 20, 20))
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = PngInfo()
    info.add_text("pageOrigin", f"{x0},{y0}")
    img.save(dest, pnginfo=info)
    return {
        "path": str(dest),
        "width": w,
        "height": h,
        "pageOrigin": [x0, y0],
        "synthetic": True,
    }


def _ternary_frame_image(draft: dict[str, Any], dest: Path, margin: int = 80) -> dict[str, Any]:
    """Crop the atlas page around the calibrated triangle, or a blank placeholder."""
    from PIL.PngImagePlugin import PngInfo

    x0, y0, x1, y1, _corners, _components = _triangle_page_bbox(draft, margin=margin)
    render = _ensure_page_render(draft)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if render is not None:
        with Image.open(render) as page:
            page = page.convert("RGB")
            x1c = min(x1, page.width)
            y1c = min(y1, page.height)
            x0c = max(0, min(x0, x1c - 1))
            y0c = max(0, min(y0, y1c - 1))
            crop = page.crop((x0c, y0c, x1c, y1c))
        info = PngInfo()
        info.add_text("pageOrigin", f"{x0c},{y0c}")
        crop.save(dest, pnginfo=info)
        return {
            "path": str(dest),
            "width": crop.width,
            "height": crop.height,
            "pageOrigin": [x0c, y0c],
            "synthetic": False,
            "cleanScan": True,
        }
    return _synthetic_triangle_image(draft, dest, margin=margin)


def _binary_frame_image(draft: dict[str, Any], dest: Path, margin: int = 60) -> dict[str, Any]:
    """Crop the atlas page to the binary axes frame, or a blank placeholder."""
    from PIL.PngImagePlugin import PngInfo

    axes = axes_from_digitization(draft)
    if axes is None:
        raise ValueError("Binary draft has no axes — cannot build a review image")
    x0, y0, x1, y1 = axes.page_bbox(margin=float(margin))
    render = _ensure_page_render(draft)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if render is not None:
        with Image.open(render) as page:
            page = page.convert("RGB")
            x1 = min(x1, page.width)
            y1 = min(y1, page.height)
            x0 = max(0, min(x0, x1 - 1))
            y0 = max(0, min(y0, y1 - 1))
            crop = page.crop((x0, y0, x1, y1))
        info = PngInfo()
        info.add_text("pageOrigin", f"{x0},{y0}")
        crop.save(dest, pnginfo=info)
        return {
            "path": str(dest),
            "width": crop.width,
            "height": crop.height,
            "pageOrigin": [x0, y0],
            "synthetic": False,
            "cleanScan": True,
        }
    w, h = max(x1 - x0, 100), max(y1 - y0, 100)
    img = Image.new("RGB", (w, h), (236, 236, 236))
    info = PngInfo()
    info.add_text("pageOrigin", f"{x0},{y0}")
    img.save(dest, pnginfo=info)
    return {
        "path": str(dest),
        "width": w,
        "height": h,
        "pageOrigin": [x0, y0],
        "synthetic": True,
    }


def _render_page_path(draft: dict[str, Any]) -> Path | None:
    name = DiagramPageStore.file_name(draft)
    if name is None:
        return None
    path = RP.work_dir() / "renders" / name
    return path if path.is_file() else None


def _ensure_page_render(draft: dict[str, Any]) -> Path | None:
    """Return the atlas page raster: working render, stored page, or a new render.

    Runs inside the source-extractor / python container (same PYTHONPATH as Analyze).
    Returns ``None`` when the PDF is unavailable so callers can use a synthetic frame.
    """
    existing = _render_page_path(draft)
    source = draft.get("source") or {}
    ref = source.get("ref")
    page = source.get("pdfPage")
    if existing is not None and ref and page is not None:
        if _render_matches_source(existing, str(ref)):
            return existing
        try:
            existing.unlink()
        except OSError:
            return existing
        existing = None
    if existing is not None:
        return existing
    if not ref or page is None:
        return None
    stored = DiagramPageStore(RP.dataset_dir()).page(draft)
    if stored is not None and _render_matches_source(stored, str(ref)):
        return stored
    try:
        from phase_diagrams.cli.common import _page_image
        from source_extract.diagrams.config.source_registry import SourceRegistry

        _page_image(SourceRegistry(RP.dataset_dir()), RP.work_dir(), str(ref), int(page))
    except (OSError, FileNotFoundError, KeyError, ValueError, ImportError):
        return _render_page_path(draft)
    return _render_page_path(draft)


def _render_matches_source(render: Path, ref: str) -> bool:
    """A raster source that was recropped must not keep the previous full-page cache."""
    try:
        from source_extract.diagrams.config.source_registry import SourceRegistry

        source = SourceRegistry(RP.dataset_dir()).pdf_path(ref)
    except (OSError, FileNotFoundError, KeyError, ValueError, ImportError):
        return True
    if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        return True
    try:
        with Image.open(source) as picture, Image.open(render) as cached:
            return picture.size == cached.size
    except OSError:
        return True


def _source_is_diagram_crop(draft: dict[str, Any], meta: dict[str, Any]) -> bool:
    """True when the page raster is already the diagram crop, so origin 0,0 is real."""
    render = _ensure_page_render(draft)
    if render is None:
        return False
    try:
        with Image.open(render) as page:
            return page.width == int(meta["width"]) and page.height == int(meta["height"])
    except OSError:
        return False


def _copy_pipeline_png_as_base(png: Path, dest: Path, meta: dict[str, Any]) -> dict[str, Any]:
    """Use an extract/auto overlay as the session base when the page render is unavailable."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    from PIL.PngImagePlugin import PngInfo

    out = dict(meta)
    try:
        with Image.open(png) as im:
            rgb = im.convert("RGB")
            info = PngInfo()
            origin = out.get("pageOrigin") or [0, 0]
            info.add_text("pageOrigin", f"{int(origin[0])},{int(origin[1])}")
            rgb.save(dest, pnginfo=info)
            out["width"] = rgb.width
            out["height"] = rgb.height
        out["path"] = str(dest)
    except OSError:
        out["path"] = str(png)
    out["synthetic"] = False
    out["cleanScan"] = False
    return out


def _clean_scan_crop(
    draft: dict[str, Any],
    *,
    page_origin: tuple[int, int],
    width: int,
    height: int,
    dest: Path,
) -> dict[str, Any] | None:
    """Crop the atlas page raster (no drawn curves) for the canvas background."""
    render = _ensure_page_render(draft)
    if render is None:
        return None
    ox, oy = page_origin
    with Image.open(render) as page:
        page = page.convert("RGB")
        x1 = min(ox + width, page.width)
        y1 = min(oy + height, page.height)
        if x1 <= ox or y1 <= oy:
            return None
        crop = page.crop((ox, oy, x1, y1))
    dest.parent.mkdir(parents=True, exist_ok=True)
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("pageOrigin", f"{ox},{oy}")
    crop.save(dest, pnginfo=info)
    return {
        "path": str(dest),
        "width": crop.width,
        "height": crop.height,
        "pageOrigin": [ox, oy],
        "synthetic": False,
        "cleanScan": True,
    }

