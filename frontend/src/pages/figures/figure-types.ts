export type FigureTool = 'select' | 'move' | 'add' | 'delete' | 'seed';

export type FigureReviewStatus = 'open' | 'edited' | 'confirmed' | 'confirmed-edited';

export type FigureCurveStyle = 'solid' | 'dashed' | 'dotted' | 'dash_dot' | 'unknown';

export type FigureSeries = {
  id: string;
  shape: string;
  legendBox?: number[];
  legendUrl?: string;
};

export type FigureMark = {
  id: string;
  series: string;
  xPage: number;
  yPage: number;
  xValue?: number;
  yValue?: number;
  status?: string;
};

export type FigureCurvePoint = {
  xPage: number;
  yPage: number;
  xValue?: number;
  yValue?: number;
};

export type FigureCurve = {
  id: string;
  series?: string | null;
  style: FigureCurveStyle | string;
  source?: string;
  points: FigureCurvePoint[];
  anchors?: FigureCurvePoint[];
};

export type FigureSession = {
  id: string;
  figureId: string;
  ref?: string;
  series: FigureSeries[];
  marks: FigureMark[];
  curves?: FigureCurve[];
  plotBox?: number[];
  xName?: string;
  yName?: string;
  xTicks?: number[][];
  yTicks?: number[][];
  logX?: boolean;
  logY?: boolean;
  undoDepth?: number;
  confirmed?: boolean;
  reviewStatus?: FigureReviewStatus;
  datasetStored?: boolean;
  datasetPath?: string | null;
  imageUrl: string;
  note?: string;
};

export type FigureRow = {
  id: string;
  ref?: string;
  markCount: number;
  edited?: boolean;
  confirmed?: boolean;
  reviewStatus?: FigureReviewStatus;
  datasetStored?: boolean;
  datasetFile?: boolean;
  series: FigureSeries[];
};

export const FIGURE_SERIES_COLORS = [
  '#e41a1c',
  '#377eb8',
  '#4daf4a',
  '#984ea3',
  '#ff7f00',
  '#a65628',
  '#f781bf',
  '#00a8c6',
];

export const FIGURE_CURVE_STYLES: FigureCurveStyle[] = [
  'solid',
  'dashed',
  'dotted',
  'dash_dot',
  'unknown',
];
