import type { SessionView } from '../types';

const RULER_STEP_C = 10;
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
): void {
  const axes = view?.axes;
  if (!axes?.y?.values?.length) return;
  const originY = Number(pageOrigin?.[1] || 0);
  const temps = rulerTemperatures(axes.y.values);
  const left = 0;
  const right = imageWidth;
  ctx.save();
  ctx.lineWidth = 1 / scale;
  ctx.font = `600 ${11 / scale}px sans-serif`;
  for (const temperature of temps) {
    const pageY = temperaturePageY(axes, temperature);
    if (pageY == null) continue;
    const y = pageY - originY;
    const zero = Math.abs(temperature) < 0.05;
    ctx.strokeStyle = zero ? RULER_ZERO : RULER_STROKE;
    ctx.setLineDash(zero ? [] : [6 / scale, 5 / scale]);
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(right, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = zero ? RULER_ZERO : RULER_LABEL;
    ctx.fillText(`${temperature}°C`, 6 / scale, y - 3 / scale);
  }
  const ticks = axes.y.pixels || [];
  ctx.strokeStyle = '#7ee0ff';
  ctx.lineWidth = 1.4 / scale;
  for (const pixel of ticks) {
    const y = Number(pixel) - originY;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(14 / scale, y);
    ctx.stroke();
  }
  ctx.restore();
}

function rulerTemperatures(values: number[]): number[] {
  const nums = values.map(Number).filter((value) => Number.isFinite(value));
  if (!nums.length) return [];
  const low = Math.floor(Math.min(...nums) / RULER_STEP_C) * RULER_STEP_C - RULER_STEP_C;
  const high = Math.ceil(Math.max(...nums) / RULER_STEP_C) * RULER_STEP_C + RULER_STEP_C;
  const temps: number[] = [];
  for (let temperature = high; temperature >= low; temperature -= RULER_STEP_C) {
    temps.push(temperature);
  }
  return temps;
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
