import type { SessionView } from '../types';

/** Pixel radius that treats two liquidus anchors as one point. Matches the review coalesce radius. */
export const LIQUIDUS_POINT_RADIUS_PX = 4;

type LiquidusBranch = NonNullable<SessionView['liquidus']>[number];

/** Freezing sections stay separate by phase, and a click selects the whole connected path. */
export function connectedFreezingIndexes(
  liquidus: LiquidusBranch[] | undefined,
  index: number,
): number[] {
  const branches = liquidus || [];
  const start = branches.find((branch) => branch.index === index);
  if (!start || isBoiling(start.phase)) return [index];
  const linked = new Set<number>([index]);
  let grew = true;
  while (grew) {
    grew = false;
    for (const branch of branches) {
      if (linked.has(branch.index) || isBoiling(branch.phase)) continue;
      if ([...linked].some((other) => sectionsMeet(branches, other, branch.index))) {
        linked.add(branch.index);
        grew = true;
      }
    }
  }
  return [...linked].sort((a, b) => a - b);
}

export function freezingCurveSelected(
  selected: { kind: string; index: number; pointIndex?: number } | null,
  liquidus: LiquidusBranch[] | undefined,
  branchIndex: number,
): boolean {
  if (!selected || selected.kind !== 'liquidus' || selected.pointIndex != null) return false;
  return connectedFreezingIndexes(liquidus, selected.index).includes(branchIndex);
}

export function nearestFreezingSection(
  liquidus: LiquidusBranch[] | undefined,
  index: number,
  pixel: [number, number],
): number {
  const indexes = connectedFreezingIndexes(liquidus, index);
  let best = index;
  let bestGap = Number.POSITIVE_INFINITY;
  for (const branchIndex of indexes) {
    const branch = (liquidus || []).find((item) => item.index === branchIndex);
    const gap = strokeGap(branch?.pixels || [], pixel);
    if (gap < bestGap) {
      bestGap = gap;
      best = branchIndex;
    }
  }
  return best;
}

export function handleAlreadyDrawn(
  handles: Array<number[] | undefined>,
  point: number[],
): boolean {
  return handles.some((handle) => handle && near(handle, point));
}

function isBoiling(phase: string | null | undefined): boolean {
  return String(phase || '').toLowerCase() === 'boiling';
}

function sectionsMeet(branches: LiquidusBranch[], left: number, right: number): boolean {
  const a = branches.find((branch) => branch.index === left);
  const b = branches.find((branch) => branch.index === right);
  const aEnds = ends(a);
  const bEnds = ends(b);
  return aEnds.some((point) => bEnds.some((other) => near(point, other)));
}

function ends(branch: LiquidusBranch | undefined): number[][] {
  const handles = branch?.handles || [];
  if (handles.length < 1) return [];
  return [handles[0], handles[handles.length - 1]].filter((point) => point && point.length >= 2);
}

function near(left: number[], right: number[]): boolean {
  return Math.hypot(Number(left[0]) - Number(right[0]), Number(left[1]) - Number(right[1])) <= LIQUIDUS_POINT_RADIUS_PX;
}

function strokeGap(pixels: number[][], pixel: [number, number]): number {
  let best = Number.POSITIVE_INFINITY;
  for (let i = 0; i < pixels.length - 1; i++) {
    const a = pixels[i];
    const b = pixels[i + 1];
    if (!a || !b) continue;
    best = Math.min(best, segmentGap(pixel, a, b));
  }
  return best;
}

function segmentGap(point: [number, number], start: number[], end: number[]): number {
  const dx = Number(end[0]) - Number(start[0]);
  const dy = Number(end[1]) - Number(start[1]);
  const span = dx * dx + dy * dy;
  if (span <= 1e-9) return Math.hypot(point[0] - Number(start[0]), point[1] - Number(start[1]));
  const along = Math.max(
    0,
    Math.min(1, ((point[0] - Number(start[0])) * dx + (point[1] - Number(start[1])) * dy) / span),
  );
  return Math.hypot(point[0] - (Number(start[0]) + along * dx), point[1] - (Number(start[1]) + along * dy));
}
