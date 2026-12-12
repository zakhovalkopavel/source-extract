"""
source_extract.diagrams.constants.curve_fit — Tolerances for binary curve construction.
"""
from __future__ import annotations

CURVE_FIT = {
    "tolerancePx": 2.5,
    "sampleStepPx": 3.0,
    "maxAutoDegree": 8,
    "maxManualDegree": 3,
    "smoothRadius": 16,
    "headingSpan": 22,
    "cornerDeg": 48.0,
    "curvatureFloor": 0.0025,
    "mergePx": 36.0,
    "minSpanPx": 40.0,
    "fitMarginPx": 12.0,
    "monotoneWt": 0.6,
    "monotoneC": 3.0,
    "minStroke": 8,
    "fitSmoothRadius": 8,
    "corridorPx": 24.0,
    "reversePx": 4.0,
    "spikeReach": 4,
    "refineRounds": 40,
    "refineFloorPx": 0.2,
    "refinePower": 1.5,
    "axisBandPx": 8.0,
    "axisApproachPx": 16.0,
    "axisMinRunPx": 20.0,
    "traceSnapPx": 16.0,
}
