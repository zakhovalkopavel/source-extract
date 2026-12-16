import type { SessionView } from '../types';
import { formatPlotTemperature } from '../format-plot-temperature';

/** A graduation on the extended edge can sit a fraction of a pixel outside the tick step. */
const FIELD_SLACK = 2;

const RULER_STROKE = 'rgba(255, 196, 72, 0.55)';
const RULER_ZERO = 'rgba(120, 220, 255, 0.9)';
const RULER_LABEL = '#ffe08a';

type AxisMap = { values?: number[]; pixels?: number[] };

type BinaryAxesView = {
  y?: AxisMap;
  bottomSlope?: number;
  leftSlope?: number;
  refPixel?: number[];
};

/** Page y of a temperature on the stored binary scale. */
export function temperaturePageY(axes: BinaryAxesView, temperature: number): number | null {
  const values = axes.y?.values || [];
  const pixels = axes.y?.pixels || [];
  if (values.length < 2 || values.length !== pixels.length) return null;
  const pairs = values
    .map((value, index) => ({ value: Number(value), pixel: Number(pixels[index]) }))
    .sort((a, b) => a.value - b.value);
  const xs = pairs.map((pair) => pair.value);
  const ys = pairs.map((pair) => pair.pixel);
  return interpolate(temperature, xs, ys);
}

export function drawTemperatureRuler(
  ctx: CanvasRenderingContext2D,
  view: SessionView | undefined,
  pageOrigin: number[] | undefined,
  scale: number,
  imageWidth: number,
  imageHeight = 0,
): void {
  const axes = view?.axes;
  if (!axes?.y?.values?.length) return;
  const originX = Number(pageOrigin?.[0] || 0);
  const originY = Number(pageOrigin?.[1] || 0);
  const field = frameField(axes, originX, originY, imageWidth, imageHeight);
  const temps = rulerTemperatures(axes.y.values);
  ctx.save();
  ctx.lineWidth = 1 / scale;
  ctx.font = `600 ${11 / scale}px sans-serif`;
  for (const temperature of temps) {
    const pageY = temperaturePageY(axes, temperature);
    if (pageY == null || (field && (pageY < field.pageTop - FIELD_SLACK || pageY > field.pageBottom + FIELD_SLACK))) continue;
    const y = pageY - originY;
    const left = field ? field.pageLeft - originX : 0;
    const right = field ? field.pageRight - originX : imageWidth;
    if (right - left < 4) continue;
    const zero = Math.abs(temperature) < 0.05;
    ctx.strokeStyle = zero ? RULER_ZERO : RULER_STROKE;
    ctx.setLineDash(zero ? [] : [6 / scale, 5 / scale]);
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(right, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = zero ? RULER_ZERO : RULER_LABEL;
    const insideTop = field ? field.pageTop - originY : 0;
    const roomAbove = y - 14 / scale >= insideTop;
    const labelY = roomAbove ? y - 3 / scale : y + 12 / scale;
    ctx.fillText(`${formatPlotTemperature(temperature)}°C`, left + 6 / scale, labelY);
  }
  const ticks = axes.y.pixels || [];
  ctx.strokeStyle = '#7ee0ff';
  ctx.lineWidth = 1.4 / scale;
  const tickLeft = field ? field.pageLeft - originX : 0;
  for (const pixel of ticks) {
    const pageY = Number(pixel);
    if (field && (pageY < field.pageTop || pageY > field.pageBottom)) continue;
    const y = pageY - originY;
    ctx.beginPath();
    ctx.moveTo(tickLeft, y);
    ctx.lineTo(tickLeft + 14 / scale, y);
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Page-space interior of the binary plot frame.
 *
 * Corners come from the axis ticks and the reference pixel. A plate often omits
 * the last label (NaCl is stored through 30% while the frame runs to 40%), so
 * each side grows by one tick interval when that interval still lies on the scan.
 */
function frameField(
  axes: NonNullable<SessionView['axes']>,
  originX: number,
  originY: number,
  imageWidth: number,
  imageHeight: number,
): {
  pageLeft: number;
  pageRight: number;
  pageTop: number;
  pageBottom: number;
} | null {
  const xPixels = finitePixels(axes.x?.pixels);
  const yPixels = finitePixels(axes.y?.pixels);
  const ref = axes.refPixel;
  const xs = [...xPixels];
  const ys = [...yPixels];
  if (ref && ref.length >= 2 && Number.isFinite(Number(ref[0])) && Number.isFinite(Number(ref[1]))) {
    xs.push(Number(ref[0]));
    ys.push(Number(ref[1]));
  }
  if (xs.length < 2 || ys.length < 2) return null;
  let pageLeft = Math.min(...xs);
  let pageRight = Math.max(...xs);
  let pageTop = Math.min(...ys);
  let pageBottom = Math.max(...ys);
  if (imageWidth > 0 && imageHeight > 0) {
    pageLeft = extendInside(pageLeft, -1, endStep(xPixels, false), originX, originX + imageWidth);
    pageRight = extendInside(pageRight, 1, endStep(xPixels, true), originX, originX + imageWidth);
    pageTop = extendInside(pageTop, -1, endStep(yPixels, false), originY, originY + imageHeight);
    pageBottom = extendInside(pageBottom, 1, endStep(yPixels, true), originY, originY + imageHeight);
  }
  return { pageLeft, pageRight, pageTop, pageBottom };
}

/**
 * Pixel width of the interval just outside one end of the tick list.
 * A gap about twice the usual spacing is a missed label, so the usual spacing is used.
 */
function endStep(pixels: number[], atHighPixel: boolean): number {
  const sorted = [...pixels].sort((a, b) => a - b);
  if (sorted.length < 2) return 0;
  const endGap = atHighPixel
    ? sorted[sorted.length - 1] - sorted[sorted.length - 2]
    : sorted[1] - sorted[0];
  const usual = pixelStep(pixels);
  if (usual > 4 && endGap > usual * 1.5) return usual;
  return endGap;
}

/** One printed tick interval, in page pixels. A doubled gap (a missed label) is ignored. */
function pixelStep(pixels: number[]): number {
  const sorted = [...pixels].sort((a, b) => a - b);
  const gaps: number[] = [];
  for (let index = 1; index < sorted.length; index += 1) {
    const gap = sorted[index] - sorted[index - 1];
    if (gap > 1) gaps.push(gap);
  }
  if (!gaps.length) return 0;
  gaps.sort((a, b) => a - b);
  return gaps[Math.floor((gaps.length - 1) / 2)];
}

function extendInside(
  edge: number,
  direction: number,
  step: number,
  imageMin: number,
  imageMax: number,
): number {
  if (!(step > 4)) return edge;
  const next = edge + direction * step;
  if (next < imageMin || next > imageMax) return edge;
  return next;
}

function finitePixels(pixels: number[] | undefined): number[] {
  return (pixels || []).map(Number).filter((value) => Number.isFinite(value));
}

/** Spacing of the printed temperature labels, in °C. */
export function printedTemperatureStep(values: number[]): number {
  const ticks = uniqueTicks(values);
  if (ticks.length < 2) return 10;
  const gaps = consecutiveGaps(ticks);
  if (!gaps.length) return 10;
  const mode = modeGap(gaps);
  const regular = gaps.filter((gap) => isMultiple(gap, mode));
  const basis = regular.length ? regular : gaps;
  let step = basis[0];
  for (const gap of basis.slice(1)) step = gcdTenths(step, gap);
  if (step < 1) return mode;
  return step;
}

function rulerTemperatures(values: number[]): number[] {
  const ticks = uniqueTicks(values);
  if (!ticks.length) return [];
  const step = printedTemperatureStep(ticks);
  const anchor = ticks[0];
  const lowIndex = -1;
  const highIndex = Math.ceil((ticks[ticks.length - 1] - anchor) / step) + 1;
  const temps: number[] = [];
  for (let index = highIndex; index >= lowIndex; index -= 1) {
    temps.push(Math.round((anchor + index * step) * 10) / 10);
  }
  return temps;
}

function uniqueTicks(values: number[]): number[] {
  const ticks = [
    ...new Set(
      values
        .map((value) => Math.round(Number(value) * 10) / 10)
        .filter((value) => Number.isFinite(value)),
    ),
  ];
  ticks.sort((a, b) => a - b);
  return ticks;
}

function consecutiveGaps(ticks: number[]): number[] {
  const gaps: number[] = [];
  for (let index = 1; index < ticks.length; index += 1) {
    const gap = Math.round((ticks[index] - ticks[index - 1]) * 10) / 10;
    if (gap > 0) gaps.push(gap);
  }
  return gaps;
}

function modeGap(gaps: number[]): number {
  const counts = new Map<number, number>();
  for (const gap of gaps) counts.set(gap, (counts.get(gap) || 0) + 1);
  let best = gaps[0];
  let bestCount = 0;
  for (const [gap, count] of counts) {
    if (count > bestCount || (count === bestCount && gap < best)) {
      best = gap;
      bestCount = count;
    }
  }
  return best;
}

function isMultiple(gap: number, step: number): boolean {
  if (step <= 0) return false;
  const ratio = gap / step;
  return Math.abs(ratio - Math.round(ratio)) < 0.08;
}

function gcdTenths(a: number, b: number): number {
  let x = Math.abs(Math.round(a * 10));
  let y = Math.abs(Math.round(b * 10));
  while (y) {
    const next = x % y;
    x = y;
    y = next;
  }
  return x / 10;
}

function interpolate(x: number, xs: number[], ys: number[]): number {
  if (x <= xs[0]) {
    return ys[0] + ((x - xs[0]) * (ys[1] - ys[0])) / (xs[1] - xs[0]);
  }
  if (x >= xs[xs.length - 1]) {
    const last = xs.length - 1;
    return ys[last] + ((x - xs[last]) * (ys[last] - ys[last - 1])) / (xs[last] - xs[last - 1]);
  }
  for (let index = 1; index < xs.length; index += 1) {
    if (x <= xs[index]) {
      const t = (x - xs[index - 1]) / (xs[index] - xs[index - 1]);
      return ys[index - 1] + t * (ys[index] - ys[index - 1]);
    }
  }
  return ys[ys.length - 1];
}
