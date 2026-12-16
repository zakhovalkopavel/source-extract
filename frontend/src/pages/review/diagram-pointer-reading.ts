import { barycentricUnclamped } from './canvas/triangleMap';
import type { Point2, SessionView } from './types';
import { formatComposition } from './format-composition';
import { formatPlotTemperature } from './format-plot-temperature';
import { viewInvariants } from './canvas/viewInvariants';

/** Barycentric weight below this is outside the triangle. */
const TRIANGLE_OUTSIDE = -0.03;

/** Nearest isotherm farther than this does not support a temperature estimate. */
const MAX_ISOTHERM_DISTANCE_PX = 280;

type AxisMap = { values?: number[]; pixels?: number[] };

export type DiagramPointerReading = {
  temperature_C: number | null;
  /** True when ternary temperature is interpolated between isotherms. */
  temperatureEstimated: boolean;
  composition: string;
};

export type DiagramPointerOptions = {
  /** Image pixels. A labeled invariant this close supplies its temperature. */
  invariantSnapPx?: number;
  /** Image pixels. An isotherm this close supplies its labeled temperature. */
  isothermSnapPx?: number;
};

/** Temperature and composition under the diagram pointer. */
export function diagramPointerReading(
  view: SessionView | undefined,
  imagePoint: Point2,
  pageOrigin?: number[],
  options?: DiagramPointerOptions,
): DiagramPointerReading | null {
  if (!view) return null;
  const binary = binaryReading(view, imagePoint, pageOrigin);
  if (binary) return binary;
  return ternaryReading(view, imagePoint, options);
}

/** One line for temperature, one for composition. */
export function diagramPointerLines(reading: DiagramPointerReading): string[] {
  const lines: string[] = [];
  if (reading.temperature_C != null && Number.isFinite(reading.temperature_C)) {
    const prefix = reading.temperatureEstimated ? '~' : '';
    lines.push(`${prefix}${formatPlotTemperature(reading.temperature_C)}°C`);
  }
  if (reading.composition) lines.push(reading.composition);
  return lines;
}

function binaryReading(
  view: SessionView,
  imagePoint: Point2,
  pageOrigin?: number[],
): DiagramPointerReading | null {
  const axes = view.axes;
  if (!axes?.x?.values || !axes.y?.values) return null;
  if (axes.x.values.length < 2 || axes.y.values.length < 2) return null;
  const originX = Number(pageOrigin?.[0] || 0);
  const originY = Number(pageOrigin?.[1] || 0);
  const pageX = imagePoint[0] + originX;
  const pageY = imagePoint[1] + originY;
  const ref = axes.refPixel || [0, 0];
  const bottom = Number(axes.bottomSlope || 0);
  const left = Number(axes.leftSlope || 0);
  const yLevel = pageY - bottom * (pageX - Number(ref[0] || 0));
  const xLevel = pageX - left * (pageY - Number(ref[1] || 0));
  const xWt = axisValue(axes.x, xLevel);
  const temperature = axisValue(axes.y, yLevel);
  if (xWt == null && temperature == null) return null;
  return {
    temperature_C: temperature,
    temperatureEstimated: false,
    composition: xWt == null ? '' : binaryComposition(view, xWt),
  };
}

function binaryComposition(view: SessionView, xWt: number): string {
  const components = view.components || [];
  const xName = view.xComponent;
  if (!xName) return `${xWt.toFixed(1)} wt%`;
  const other = components.find((name) => name !== xName);
  if (!other) return formatComposition({ [xName]: xWt });
  const values: Record<string, number> = { [xName]: xWt, [other]: 100 - xWt };
  const ordered: Record<string, number> = {};
  for (const name of components.length ? components : [xName, other]) {
    if (values[name] != null) ordered[name] = values[name];
  }
  return formatComposition(ordered);
}

function ternaryReading(
  view: SessionView,
  imagePoint: Point2,
  options?: DiagramPointerOptions,
): DiagramPointerReading | null {
  const components = view.components || [];
  const corners = asCorners(view.cornersImage);
  if (!corners || components.length !== 3) return null;
  const weights = barycentricUnclamped(imagePoint, corners);
  if (weights.some((weight) => weight < TRIANGLE_OUTSIDE)) return null;
  const composition = ternaryComposition(components, weights);
  const temperature = ternaryTemperature(view, imagePoint, options);
  if (!composition && !temperature) return null;
  return {
    temperature_C: temperature?.temperature_C ?? null,
    temperatureEstimated: temperature?.estimated ?? false,
    composition,
  };
}

function ternaryComposition(components: string[], weights: [number, number, number]): string {
  const clipped = weights.map((weight) => Math.max(0, weight));
  const sum = clipped[0] + clipped[1] + clipped[2];
  if (sum <= 0) return '';
  const record: Record<string, number> = {};
  components.forEach((name, index) => {
    record[name] = (clipped[index] / sum) * 100;
  });
  return formatComposition(record);
}

function ternaryTemperature(
  view: SessionView,
  imagePoint: Point2,
  options?: DiagramPointerOptions,
): { temperature_C: number; estimated: boolean } | null {
  const invariantSnap = options?.invariantSnapPx ?? 12;
  const isothermSnap = options?.isothermSnapPx ?? 5;
  const labeled = nearestInvariantTemperature(view, imagePoint);
  if (labeled && labeled.distance <= invariantSnap) {
    return { temperature_C: labeled.temperature, estimated: false };
  }
  const curves = isothermDistances(view, imagePoint);
  if (!curves.length) return null;
  const nearest = curves[0];
  if (nearest.distance <= isothermSnap) {
    return { temperature_C: nearest.temperature, estimated: false };
  }
  const other = curves.find((row) => Math.abs(row.temperature - nearest.temperature) > 0.05);
  if (
    !other ||
    nearest.distance > MAX_ISOTHERM_DISTANCE_PX ||
    other.distance > MAX_ISOTHERM_DISTANCE_PX
  ) {
    return null;
  }
  const d1 = Math.max(nearest.distance, 0.5);
  const d2 = Math.max(other.distance, 0.5);
  const temperature = (nearest.temperature / d1 + other.temperature / d2) / (1 / d1 + 1 / d2);
  return { temperature_C: temperature, estimated: true };
}

function nearestInvariantTemperature(
  view: SessionView,
  imagePoint: Point2,
): { temperature: number; distance: number } | null {
  let best: { temperature: number; distance: number } | null = null;
  for (const inv of viewInvariants(view)) {
    if (inv.temperature_C == null) continue;
    const temperature = Number(inv.temperature_C);
    if (!Number.isFinite(temperature) || !inv.pixel || inv.pixel.length < 2) continue;
    const distance = Math.hypot(imagePoint[0] - Number(inv.pixel[0]), imagePoint[1] - Number(inv.pixel[1]));
    if (!best || distance < best.distance) best = { temperature, distance };
  }
  return best;
}

function isothermDistances(
  view: SessionView,
  imagePoint: Point2,
): Array<{ temperature: number; distance: number }> {
  const rows: Array<{ temperature: number; distance: number }> = [];
  for (const iso of view.isotherms || []) {
    if (iso.temperature_C == null) continue;
    const temperature = Number(iso.temperature_C);
    if (!Number.isFinite(temperature)) continue;
    const pixels = iso.pixels || [];
    const distance = polylineDistance(imagePoint, pixels, Boolean(iso.closed));
    if (distance == null) continue;
    rows.push({ temperature, distance });
  }
  rows.sort((a, b) => a.distance - b.distance);
  return rows;
}

function asCorners(raw: number[][] | undefined): Point2[] | null {
  if (!raw || raw.length < 3) return null;
  const corners: Point2[] = [];
  for (let index = 0; index < 3; index += 1) {
    const corner = raw[index];
    if (!corner || corner.length < 2) return null;
    corners.push([Number(corner[0]), Number(corner[1])]);
  }
  return corners;
}

function axisValue(axis: AxisMap, pixel: number): number | null {
  const values = axis.values || [];
  const pixels = axis.pixels || [];
  if (values.length < 2 || values.length !== pixels.length) return null;
  const pairs = values
    .map((value, index) => ({ value: Number(value), pixel: Number(pixels[index]) }))
    .filter((pair) => Number.isFinite(pair.value) && Number.isFinite(pair.pixel))
    .sort((a, b) => a.pixel - b.pixel);
  const xs: number[] = [];
  const ys: number[] = [];
  for (const pair of pairs) {
    if (xs.length && pair.pixel <= xs[xs.length - 1]) continue;
    xs.push(pair.pixel);
    ys.push(pair.value);
  }
  if (xs.length < 2) return null;
  return interpolate(pixel, xs, ys);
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

function polylineDistance(point: Point2, pixels: number[][], closed: boolean): number | null {
  const pts = pixels.filter((row) => row && row.length >= 2);
  if (!pts.length) return null;
  if (pts.length === 1) {
    return Math.hypot(point[0] - Number(pts[0][0]), point[1] - Number(pts[0][1]));
  }
  const loop =
    closed ||
    (pts.length >= 3 &&
      Math.hypot(Number(pts[0][0]) - Number(pts[pts.length - 1][0]), Number(pts[0][1]) - Number(pts[pts.length - 1][1])) <=
        2);
  const segments = loop ? pts.length : pts.length - 1;
  let best = Infinity;
  for (let index = 0; index < segments; index += 1) {
    const a = pts[index];
    const b = pts[(index + 1) % pts.length];
    best = Math.min(
      best,
      segmentDistance(point, [Number(a[0]), Number(a[1])], [Number(b[0]), Number(b[1])]),
    );
  }
  return Number.isFinite(best) ? best : null;
}

function segmentDistance(point: Point2, a: Point2, b: Point2): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy;
  if (len2 <= 1e-12) return Math.hypot(point[0] - a[0], point[1] - a[1]);
  const t = Math.min(1, Math.max(0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / len2));
  return Math.hypot(point[0] - (a[0] + t * dx), point[1] - (a[1] + t * dy));
}
