"""Read and write confirmed marker-plot tables in the shared figure-read file."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from source_extract.constants.figure_review_limits import FIGURE_REVIEW_LIMITS
from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader
from source_extract.review.figure_calibrator import FigureCalibrator
from source_extract.review.figure_review_paths import FigureReviewPaths


class FigureDatasetStore:
    """Upsert one confirmed figure into ``figure-reads.json``."""

    def write(self, session: dict) -> Path:
        figure_id = FigureReviewPaths.safe_id(str(session["figureId"]))
        source_id, table_id, figure = self.split_id(figure_id)
        path = FigureReviewPaths.dataset_path(source_id)
        payload = self._load(path, source_id, str(session.get("ref") or source_id))
        table = self._table(session, figure_id, table_id, figure, payload)
        payload["tables"] = self._replace_table(payload.get("tables") or [], table)
        payload["basis"] = self._basis(payload.get("basis") or {}, table, str(session.get("ref") or ""))
        payload["units"] = self._units(payload.get("units") or {}, table)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2) + "\n")
        return path

    def read(self, figure_id: str) -> dict:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        source_id, table_id, _figure = self.split_id(figure_id)
        path = FigureReviewPaths.dataset_path(source_id)
        if not path.is_file():
            raise FileNotFoundError(figure_id)
        payload = json.loads(path.read_text())
        table = next((item for item in payload.get("tables") or [] if item.get("id") == table_id), None)
        return {
            "path": self.public_path(source_id),
            "figureId": figure_id,
            "tableId": table_id,
            "stored": table is not None,
            "content": path.read_text(),
        }

    def table(self, figure_id: str) -> dict | None:
        figure_id = FigureReviewPaths.safe_id(figure_id)
        source_id, table_id, _figure = self.split_id(figure_id)
        path = FigureReviewPaths.dataset_path(source_id)
        if not path.is_file():
            return None
        payload = json.loads(path.read_text())
        for item in payload.get("tables") or []:
            if item.get("id") == table_id:
                return item
        return None

    def matches(self, figure_id: str, marks: list[dict]) -> bool:
        table = self.table(figure_id)
        if table is None:
            return False
        stored = self._stored_keys(table)
        current = self._mark_keys(marks)
        return stored == current

    def public_path(self, source_id: str) -> str:
        return f"shared/processed/heat-transfer/{source_id}/figure-reads.json"

    def split_id(self, figure_id: str) -> tuple[str, str, str]:
        match = re.fullmatch(r"(.+)-fig(.+)", figure_id)
        if match is None:
            return figure_id, figure_id, figure_id
        return match.group(1), f"fig{match.group(2)}", match.group(2)

    def _load(self, path: Path, source_id: str, ref: str) -> dict:
        if path.is_file():
            return json.loads(path.read_text())
        return {
            "format": {"id": "htc-figure-read", "version": 1},
            "id": f"{source_id}-figure-reads",
            "content": "figure-reads",
            "confidence": "figure-read",
            "basis": {"ref": ref, "pages": ""},
            "units": {"xPage": "px", "yPage": "px"},
            "tables": [],
        }

    def _table(
        self,
        session: dict,
        figure_id: str,
        table_id: str,
        figure: str,
        payload: dict,
    ) -> dict:
        previous = next(
            (item for item in payload.get("tables") or [] if item.get("id") == table_id),
            {},
        )
        config = MarkerPlotConfigLoader().load(FigureReviewPaths.config_path(figure_id))
        x_name = str(session.get("xName") or config.x_name)
        y_name = str(session.get("yName") or config.y_name)
        table = {
            **previous,
            "id": table_id,
            "figure": previous.get("figure") or figure,
            "x": x_name,
            "y": y_name,
            "series": self._series(session, figure_id, x_name, y_name, previous),
        }
        pages = previous.get("pages") or self._pages(config.page_image)
        if pages:
            table["pages"] = pages
        return table

    def _series(
        self,
        session: dict,
        figure_id: str,
        x_name: str,
        y_name: str,
        previous: dict,
    ) -> list[dict]:
        old = {str(item.get("id")): item for item in previous.get("series") or []}
        calibrator = FigureCalibrator()
        grouped: dict[str, list[dict]] = {
            str(item["id"]): [] for item in session.get("series") or []
        }
        for mark in session.get("marks") or []:
            series_id = str(mark.get("series"))
            grouped.setdefault(series_id, [])
            calibrated = calibrator.apply(figure_id, mark)
            grouped[series_id].append(calibrated)
        rows = []
        shapes = {
            str(item["id"]): str(item.get("shape") or "")
            for item in session.get("series") or []
        }
        for series_id, marks in grouped.items():
            prior = dict(old.get(series_id) or {})
            points = sorted(marks, key=lambda row: (float(row["xPage"]), float(row["yPage"])))
            numbered = []
            for index, mark in enumerate(points, start=1):
                numbered.append(self._point(index, mark, x_name, y_name))
            row = {
                **prior,
                "id": series_id,
                "marker": prior.get("marker") or series_id,
                "points": numbered,
            }
            if "markerShape" not in row and shapes.get(series_id):
                row["markerShape"] = shapes[series_id]
            rows.append(row)
        return rows

    def _point(self, index: int, mark: dict, x_name: str, y_name: str) -> dict:
        digits = int(FIGURE_REVIEW_LIMITS["stored_value_digits"])
        uncertainty = int(FIGURE_REVIEW_LIMITS["stored_uncertainty_digits"])
        pixels = int(FIGURE_REVIEW_LIMITS["stored_pixel_digits"])
        return {
            "id": f"p{index}",
            x_name: self._sig(float(mark["xValue"]), digits),
            y_name: self._sig(float(mark["yValue"]), digits),
            "xPage": round(float(mark["xPage"]), pixels),
            "yPage": round(float(mark["yPage"]), pixels),
            f"{x_name}Uncertainty": self._sig(float(mark["xUncertainty"]), uncertainty),
            f"{y_name}Uncertainty": self._sig(float(mark["yUncertainty"]), uncertainty),
        }

    def _replace_table(self, tables: list[dict], table: dict) -> list[dict]:
        replaced = False
        rows = []
        for item in tables:
            if item.get("id") == table["id"]:
                rows.append(table)
                replaced = True
            else:
                rows.append(item)
        if not replaced:
            rows.append(table)
        return rows

    def _basis(self, basis: dict, table: dict, ref: str) -> dict:
        pages = [part.strip() for part in str(basis.get("pages") or "").split(",") if part.strip()]
        page = str(table.get("pages") or "").strip()
        if page and page not in pages:
            pages.append(page)
        pages.sort(key=lambda item: (len(item), item))
        return {"ref": basis.get("ref") or ref, "pages": ", ".join(pages)}

    def _units(self, units: dict, table: dict) -> dict:
        next_units = dict(units)
        next_units.setdefault("xPage", "px")
        next_units.setdefault("yPage", "px")
        next_units.setdefault(str(table["x"]), "1")
        next_units.setdefault(str(table["y"]), "1")
        return next_units

    def _pages(self, page_image: Path) -> str:
        match = re.search(r"page-p(\d+)", page_image.name)
        return match.group(1) if match else ""

    def _stored_keys(self, table: dict) -> list[tuple[str, float, float]]:
        pixels = int(FIGURE_REVIEW_LIMITS["stored_pixel_digits"])
        keys = []
        for series in table.get("series") or []:
            series_id = str(series.get("id"))
            for point in series.get("points") or []:
                keys.append(
                    (
                        series_id,
                        round(float(point["xPage"]), pixels),
                        round(float(point["yPage"]), pixels),
                    )
                )
        return sorted(keys)

    def _mark_keys(self, marks: list[dict]) -> list[tuple[str, float, float]]:
        pixels = int(FIGURE_REVIEW_LIMITS["stored_pixel_digits"])
        return sorted(
            (
                str(mark.get("series")),
                round(float(mark["xPage"]), pixels),
                round(float(mark["yPage"]), pixels),
            )
            for mark in marks
        )

    def _sig(self, value: float, digits: int) -> float:
        if value == 0:
            return 0.0
        order = math.floor(math.log10(abs(value)))
        return round(value, digits - 1 - order)
