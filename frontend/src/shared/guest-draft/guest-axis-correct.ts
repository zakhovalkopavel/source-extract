import { temperaturePageY } from '../../pages/review/canvas/temperature-ruler';
import type { ReviewSession } from '../../pages/review/types';

type Pixel = { x: number; y: number };

const BOILING_T_C = 100;
const SAME_TICK = 0.05;

/** Shift both axes so the click is the typed composition and temperature. */
export function correctGuestAxis(
  session: ReviewSession,
  pixel: Pixel,
  temperature: number,
  composition = 0,
): void {
  const view = session.view;
  const axes = view?.axes;
  if (!view || !axes?.y?.values || !axes.y.pixels) {
    throw new Error('Binary draft has no temperature axis');
  }
  const originX = Number(session.image?.pageOrigin?.[0] || 0);
  const originY = Number(session.image?.pageOrigin?.[1] || 0);
  const pageX = pixel.x + originX;
  const pageY = pixel.y + originY;
  const bottomSlope = Number(axes.bottomSlope || 0);
  const leftSlope = Number(axes.leftSlope || 0);
  const refPx = Number(axes.refPixel?.[0] || 0);
  const refPy = Number(axes.refPixel?.[1] || 0);
  const yLevel = pageY - bottomSlope * (pageX - refPx);
  const xLevel = pageX - leftSlope * (pageY - refPy);
  const yValues = axes.y.values.map(Number);
  const yPixels = axes.y.pixels.map(Number);
  const oldAxes = {
    ...axes,
    y: { values: [...yValues], pixels: [...yPixels] },
    x: axes.x
      ? { values: (axes.x.values || []).map(Number), pixels: (axes.x.pixels || []).map(Number) }
      : undefined,
  };
  axes.y = shiftScale(yValues, yPixels, temperature, yLevel);
  if (axes.x?.values && axes.x.pixels && axes.x.values.length >= 2) {
    axes.x = shiftScale(axes.x.values.map(Number), axes.x.pixels.map(Number), composition, xLevel);
  }
  for (const branch of view.liquidus || []) {
    const points = branch.points || [];
    branch.points = points.map((point) => {
      const y = temperaturePageY(oldAxes, Number(point[1]));
      const x = scalePixel(oldAxes.x?.values, oldAxes.x?.pixels, Number(point[0]));
      if (y == null) return point;
      const nextX = x == null ? point[0] : valueAt(axes.x?.values, axes.x?.pixels, x);
      return [nextX, temperatureAt(axes, y)];
    });
  }
  if (Math.abs(temperature) <= SAME_TICK) {
    moveL0(view, composition);
  }
  if (Math.abs(temperature - BOILING_T_C) <= SAME_TICK) {
    moveBoiling(view, composition);
  }
  for (const inv of view.invariants || view.points || []) {
    const y = inv.pixel?.[1];
    if (y == null) continue;
    inv.temperature_C = temperatureAt(axes, y + originY);
  }
}

/** Place L0.0 on the temperature axis at the typed composition and 0 °C. */
function moveL0(view: NonNullable<ReviewSession['view']>, composition: number): void {
  const branch = view.liquidus?.[0];
  if (!branch?.points?.length || branch.points[0].length < 2) return;
  branch.points[0] = [composition, 0];
}

/** Place the boiling end that meets the axis at the typed composition and 100 °C. */
function moveBoiling(view: NonNullable<ReviewSession['view']>, composition: number): void {
  const branch = (view.liquidus || []).find(
    (item) => String(item.phase || '').toLowerCase() === 'boiling',
  );
  if (!branch?.points?.length) return;
  const first = branch.points[0];
  const last = branch.points[branch.points.length - 1];
  if (!first || first.length < 2 || !last || last.length < 2) return;
  const useFirst =
    Math.abs(Number(first[0]) - composition) <= Math.abs(Number(last[0]) - composition);
  const index = useFirst ? 0 : branch.points.length - 1;
  branch.points[index] = [composition, BOILING_T_C];
}

function shiftScale(
  values: number[],
  pixels: number[],
  value: number,
  targetPixel: number,
): { values: number[]; pixels: number[] } {
  const current = scalePixel(values, pixels, value);
  const delta = current == null ? 0 : targetPixel - current;
  return { values: [...values], pixels: pixels.map((pixel) => pixel + delta) };
}

function interpolate(x: number, xs: number[], ys: number[]): number {
  if (x <= xs[0]) {
    return ys[0] + ((x - xs[0]) * (ys[1] - ys[0])) / (xs[1] - xs[0]);
  }
  const last = xs.length - 1;
  if (x >= xs[last]) {
    return ys[last] + ((x - xs[last]) * (ys[last] - ys[last - 1])) / (xs[last] - xs[last - 1]);
  }
  for (let index = 1; index < xs.length; index += 1) {
    if (x <= xs[index]) {
      const t = (x - xs[index - 1]) / (xs[index] - xs[index - 1]);
      return ys[index - 1] + t * (ys[index] - ys[index - 1]);
    }
  }
  return ys[last];
}

function scalePixel(values: number[] | undefined, pixels: number[] | undefined, value: number): number | null {
  if (!values || !pixels || values.length < 2 || values.length !== pixels.length) return null;
  const pairs = values
    .map((item, index) => ({ value: Number(item), pixel: Number(pixels[index]) }))
    .sort((a, b) => a.value - b.value);
  return interpolate(value, pairs.map((pair) => pair.value), pairs.map((pair) => pair.pixel));
}

function valueAt(values: number[] | undefined, pixels: number[] | undefined, pixel: number): number {
  if (!values || !pixels || values.length < 2) return 0;
  return temperatureAt({ y: { values, pixels } }, pixel);
}

function temperatureAt(axes: { y?: { values?: number[]; pixels?: number[] } }, pageY: number): number {
  const values = (axes.y?.values || []).map(Number);
  const pixels = (axes.y?.pixels || []).map(Number);
  const pairs = values
    .map((value, index) => ({ value, pixel: pixels[index] }))
    .sort((a, b) => a.pixel - b.pixel);
  const xs = pairs.map((pair) => pair.pixel);
  const ys = pairs.map((pair) => pair.value);
  if (pageY <= xs[0]) {
    return ys[0] + ((pageY - xs[0]) * (ys[1] - ys[0])) / (xs[1] - xs[0]);
  }
  const last = xs.length - 1;
  if (pageY >= xs[last]) {
    return ys[last] + ((pageY - xs[last]) * (ys[last] - ys[last - 1])) / (xs[last] - xs[last - 1]);
  }
  for (let index = 1; index < xs.length; index += 1) {
    if (pageY <= xs[index]) {
      const t = (pageY - xs[index - 1]) / (xs[index] - xs[index - 1]);
      return ys[index - 1] + t * (ys[index] - ys[index - 1]);
    }
  }
  return ys[last];
}
