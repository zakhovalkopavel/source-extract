"""Filesystem roots for marker-plot review sessions."""

from __future__ import annotations

import os
import re
from pathlib import Path

SE_FIGURE_WORK_ROOT = "SE_FIGURE_WORK_ROOT"
SE_FIGURE_DATASET_ROOT = "SE_FIGURE_DATASET_ROOT"


class FigureReviewPaths:
    """Working folders for figure configs, detector lists, and edit sessions."""

    @staticmethod
    def work_root() -> Path:
        return Path(os.environ.get(SE_FIGURE_WORK_ROOT, "/app/reports/htc"))

    @staticmethod
    def dataset_root() -> Path:
        return Path(
            os.environ.get(
                SE_FIGURE_DATASET_ROOT,
                "/app/shared/processed/heat-transfer",
            )
        )

    @staticmethod
    def dataset_path(source_id: str) -> Path:
        return (
            FigureReviewPaths.dataset_root()
            / FigureReviewPaths.safe_id(source_id)
            / "figure-reads.json"
        )

    @staticmethod
    def split_id(figure_id: str) -> tuple[str, str, str]:
        """Return the source id, table id, and figure number of a figure id."""
        match = re.fullmatch(r"(.+)-fig(.+)", figure_id)
        if match is None:
            return figure_id, figure_id, figure_id
        return match.group(1), f"fig{match.group(2)}", match.group(2)

    @staticmethod
    def stored_pages_dir(figure_id: str) -> Path:
        source_id = FigureReviewPaths.split_id(FigureReviewPaths.safe_id(figure_id))[0]
        return FigureReviewPaths.dataset_path(source_id).parent / "pages"

    @staticmethod
    def stored_config_path(figure_id: str) -> Path:
        return FigureReviewPaths.stored_pages_dir(figure_id) / f"{figure_id}.config.json"

    @staticmethod
    def pipeline_dir() -> Path:
        return FigureReviewPaths.work_root() / "figure-pipeline"

    @staticmethod
    def sessions_dir() -> Path:
        return FigureReviewPaths.work_root() / "figure-review"

    @staticmethod
    def config_path(figure_id: str) -> Path:
        """Return the working config, or the stored one when no working file exists."""
        name = f"{FigureReviewPaths.safe_id(figure_id)}.config.json"
        working = FigureReviewPaths.pipeline_dir() / name
        stored = FigureReviewPaths.stored_config_path(figure_id)
        return stored if stored.is_file() and not working.is_file() else working

    @staticmethod
    def candidates_path(figure_id: str) -> Path:
        return FigureReviewPaths.pipeline_dir() / FigureReviewPaths.safe_id(figure_id) / "candidates.json"

    @staticmethod
    def edited_path(figure_id: str) -> Path:
        return FigureReviewPaths.pipeline_dir() / FigureReviewPaths.safe_id(figure_id) / "edited.json"

    @staticmethod
    def confirmed_path(figure_id: str) -> Path:
        return (
            FigureReviewPaths.pipeline_dir()
            / FigureReviewPaths.safe_id(figure_id)
            / "confirmed.json"
        )

    @staticmethod
    def isolate_path(figure_id: str) -> Path:
        return (
            FigureReviewPaths.pipeline_dir()
            / FigureReviewPaths.safe_id(figure_id)
            / "isolate.png"
        )

    @staticmethod
    def session_path(session_id: str) -> Path:
        return FigureReviewPaths.sessions_dir() / f"{FigureReviewPaths.safe_id(session_id)}.json"

    @staticmethod
    def safe_id(value: str) -> str:
        if not value or "/" in value or "\\" in value or value in {".", ".."}:
            raise FileNotFoundError(value)
        return value
