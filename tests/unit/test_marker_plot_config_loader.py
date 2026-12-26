"""Marker-plot config loader reads series and ticks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from source_extract.diagrams.markers.marker_plot_config_loader import MarkerPlotConfigLoader

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marker_synthetic_figure import write_synthetic_page


def test_loader_reads_series_and_ticks(tmp_path: Path) -> None:
    page = tmp_path / "page.png"
    raw = write_synthetic_page(page)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(raw))
    config = MarkerPlotConfigLoader().load(path)
    assert config.figure_id == "synthetic-fig"
    assert config.ref_key == "synthetic-source"
    assert len(config.series) == 3
    assert config.x_ticks[0].value == 0.1
