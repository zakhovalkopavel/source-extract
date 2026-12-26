"""Request bodies for marker-plot review edits."""

from __future__ import annotations

from pydantic import BaseModel, Field


class FigureSessionBody(BaseModel):
    figureId: str
    forceNew: bool = False


class FigureMoveBody(BaseModel):
    markId: str
    xPage: float
    yPage: float


class FigureMarkBody(BaseModel):
    markId: str


class FigureAddBody(BaseModel):
    seriesId: str
    xPage: float
    yPage: float


class FigureSeriesBody(BaseModel):
    markId: str
    seriesId: str = Field(min_length=1)


class FigureBatchBody(BaseModel):
    markIds: list[str]


class FigureBatchSeriesBody(BaseModel):
    markIds: list[str]
    seriesId: str = Field(min_length=1)


class FigureSeedBody(BaseModel):
    waypoints: list[list[float]]
    seriesId: str | None = None
    style: str = "solid"


class FigureFitBody(BaseModel):
    seriesIds: list[str] = Field(default_factory=list)


class FigureFitPreviewBody(BaseModel):
    marks: list[dict] = Field(default_factory=list)
    seriesIds: list[str] = Field(default_factory=list)


class FigureCurveBody(BaseModel):
    curveId: str


class FigureCurveStyleBody(BaseModel):
    curveId: str
    style: str = Field(min_length=1)


class FigureAutoBody(BaseModel):
    marks: list[dict] = Field(default_factory=list)
