import { temperaturePageY } from '../../pages/review/canvas/temperature-ruler';
import type { ReviewSession } from '../../pages/review/types';

type Pixel = { x: number; y: number };

/** Remap guest liquidus temperatures after a temperature tick is moved. */
export function correctGuestAxis(
  session: ReviewSession,
  pixel: Pixel,
  temperature: number,
): void {
  const view = session.view;
  const axes = view?.axes;
  if (!view || !axes?.y?.values || !axes.y.pixels) {
    throw new Error('Binary draft has no temperature axis');
  }
  const originY = Number(session.image?.pageOrigin?.[1] || 0);
  const pageY = pixel.y + originY;
  const values = axes.y.values.map(Number);
  const pixels = axes.y.pixels.map(Number);
  const next = replaceTick(values, pixels, pageY, temperature);
  const oldAxes = { ...axes, y: { values, pixels } };
  axes.y = { values: next.values, pixels: next.pixels };
  for (const branch of view.liquidus || []) {
    const points = branch.points || [];
    branch.points = points.map((point) => {
      const y = temperaturePageY(oldAxes, Number(point[1]));
      if (y == null) return point;
      return [point[0], temperatureAt(axes, y)];
    });
  }
  if (Math.abs(temperature) <= 0.05) {
    moveL0ToZero(session, view);
  }
  for (const inv of view.invariants || view.points || []) {
    const y = inv.pixel?.[1];
    if (y == null) continue;
    inv.temperature_C = temperatureAt(axes, y + originY);
  }
}

/** Place L0.0 at 100% H2O and 0 °C when the zero tick moves. */
function moveL0ToZero(
  session: ReviewSession,
  view: NonNullable<ReviewSession['view']>,
): void {
  const branch = view.liquidus?.[0];
  if (!branch?.points?.length || branch.points[0].length < 2) return;
  const components = view.components || session.components || [];
  const xName = String(view.xComponent || '');
  const names = components.length ? components : [xName];
  if (!names.includes('H2O')) return;
  const waterWt = xName === 'H2O' ? 100 : 0;
  branch.points[0] = [waterWt, 0];
}

function replaceTick(
  values: number[],
  pixels: number[],
  pixel: number,
  temperature: number,
): { values: number[]; pixels: number[] } {
  const pairs = values.map((value, index) => ({ value, pixel: pixels[index] }));
  let replaced = false;
  const updated = pairs.map((pair) => {
    if (Math.abs(pair.value - temperature) <= 0.05) {
      replaced = true;
      return { value: temperature, pixel };
    }
    return pair;
  });
  if (!replaced) updated.push({ value: temperature, pixel });
  updated.sort((a, b) => a.pixel - b.pixel);
  return {
    values: updated.map((pair) => pair.value),
    pixels: updated.map((pair) => pair.pixel),
  };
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
