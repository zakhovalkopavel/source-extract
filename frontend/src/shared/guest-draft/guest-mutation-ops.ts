import type { ReviewSession, SessionView } from '../../pages/review/types';
import { smoothImagePolyline } from '../geometry/smooth-polyline';

type Pixel = { x: number; y: number };

export function ensureView(session: ReviewSession): SessionView {
  if (!session.view) session.view = {};
  return session.view;
}

function setPixel(arr: number[][] | undefined, index: number, pixel: Pixel): number[][] {
  const next = (arr ?? []).map((row) => [...row]);
  while (next.length <= index) next.push([pixel.x, pixel.y]);
  next[index] = [pixel.x, pixel.y];
  return next;
}

function contourList(view: SessionView, kind: string) {
  if (kind === 'isotherm') {
    if (!view.isotherms) view.isotherms = [];
    return view.isotherms;
  }
  if (!view.boundaries) view.boundaries = [];
  return view.boundaries;
}

export function movePoint(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const kind = String(body.contourKind || '');
  const index = Number(body.contourIndex);
  const pointIndex = Number(body.pointIndex);
  const pixel = body.pixel as Pixel;
  const list = contourList(view, kind) as Array<{
    index: number;
    pixels?: number[][];
    controls?: number[][];
  }>;
  const curve = list.find((c) => c.index === index) ?? list[index];
  if (!curve || !Number.isFinite(pointIndex) || !pixel) return;
  curve.pixels = setPixel(curve.pixels, pointIndex, pixel);
  curve.controls = setPixel(curve.controls, pointIndex, pixel);
}

export function moveInvariant(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const id = String(body.pointId || '');
  const pixel = body.pixel as Pixel;
  const inv = (view.invariants || view.points || []).find((p) => p.id === id);
  if (inv && pixel) inv.pixel = [pixel.x, pixel.y];
}

export function moveNode(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const nodeIndex = Number(body.nodeIndex);
  const pixel = body.pixel as Pixel;
  const node = (view.nodes || []).find((n) => (n.nodeIndex ?? n.index) === nodeIndex);
  if (node && pixel) node.pixel = [pixel.x, pixel.y];
}

export function moveCorner(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const componentIndex = Number(body.componentIndex);
  const pixel = body.pixel as Pixel;
  if (!view.cornersImage) view.cornersImage = [];
  while (view.cornersImage.length <= componentIndex) view.cornersImage.push([0, 0]);
  if (pixel) view.cornersImage[componentIndex] = [pixel.x, pixel.y];
}

export function deletePointsBatch(
  session: ReviewSession,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const items = (body.items as Array<Record<string, unknown>>) || [];
  for (const item of items) {
    const kind = String(item.contourKind || item.kind || '');
    if (kind === 'invariant' || item.pointId) {
      const id = String(item.pointId || item.id || '');
      view.invariants = (view.invariants || []).filter((p) => p.id !== id);
      view.points = (view.points || []).filter((p) => p.id !== id);
      continue;
    }
    if (kind === 'node') {
      const nodeIndex = Number(item.nodeIndex ?? item.index);
      view.nodes = (view.nodes || []).filter(
        (n) => (n.nodeIndex ?? n.index) !== nodeIndex,
      );
      continue;
    }
    const index = Number(item.contourIndex ?? item.index);
    const pointIndex = Number(item.pointIndex);
    const list = contourList(view, kind) as Array<{
      index: number;
      pixels?: number[][];
      controls?: number[][];
    }>;
    const curve = list.find((c) => c.index === index) ?? list[index];
    if (!curve || !Number.isFinite(pointIndex)) continue;
    curve.pixels = (curve.pixels || []).filter((_, i) => i !== pointIndex);
    curve.controls = (curve.controls || []).filter((_, i) => i !== pointIndex);
  }
}

export function deleteCurve(
  session: ReviewSession,
  path: string,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const index = Number(body.contourIndex);
  if (path.includes('isotherms')) {
    view.isotherms = (view.isotherms || []).filter((c) => c.index !== index);
  } else {
    view.boundaries = (view.boundaries || []).filter((c) => c.index !== index);
  }
}

export function addPoint(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const kind = String(body.contourKind || '');
  const index = Number(body.contourIndex);
  const pixel = body.pixel as Pixel;
  const list = contourList(view, kind) as Array<{
    index: number;
    pixels?: number[][];
    controls?: number[][];
  }>;
  const curve = list.find((c) => c.index === index) ?? list[index];
  if (!curve || !pixel) return;
  const pt = [pixel.x, pixel.y];
  curve.pixels = [...(curve.pixels || []), pt];
  curve.controls = [...(curve.controls || []), pt];
}

export function addInvariant(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const pixel = body.pixel as Pixel;
  const id =
    String(body.pointId || '').trim() || `G${Date.now().toString(36).slice(-6)}`;
  if (!view.invariants) view.invariants = [];
  view.invariants.push({
    id,
    label: id,
    pixel: pixel ? [pixel.x, pixel.y] : [0, 0],
    pointRole: 'invariant',
  });
  session.lastInvariantLookup = { id, resolved: false };
}

export function updateInvariant(
  session: ReviewSession,
  invariantId: string,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  if (!view.invariants) view.invariants = view.points ? [...view.points] : [];
  const inv = view.invariants.find((p) => p.id === invariantId);
  if (!inv) return;
  const newId = body.newId != null ? String(body.newId) : inv.id;
  inv.id = newId;
  if (body.temperature_C !== undefined) {
    inv.temperature_C =
      body.temperature_C == null ? null : Number(body.temperature_C);
  }
  if (Array.isArray(body.phases)) inv.phases = body.phases as string[];
  if (body.reaction !== undefined) inv.reaction = body.reaction as string | null;
  if (body.pointRole != null) {
    inv.pointRole = body.pointRole as 'compound' | 'invariant';
  }
  inv.label = newId;
}

export function deleteInvariant(session: ReviewSession, invariantId: string): void {
  const view = ensureView(session);
  view.invariants = (view.invariants || []).filter((p) => p.id !== invariantId);
  view.points = (view.points || []).filter((p) => p.id !== invariantId);
}

export function updateIsotherm(
  session: ReviewSession,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const index = Number(body.contourIndex);
  const iso =
    (view.isotherms || []).find((c) => c.index === index) ?? view.isotherms?.[index];
  if (!iso) return;
  if (body.field != null) iso.field = String(body.field);
  if (body.temperature_C != null) iso.temperature_C = Number(body.temperature_C);
  session.lastIsothermBuild = { index };
}

export function updateBoundary(
  session: ReviewSession,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const index = Number(body.contourIndex);
  const bc =
    (view.boundaries || []).find((c) => c.index === index) ?? view.boundaries?.[index];
  if (!bc) return;
  if (Array.isArray(body.fields)) bc.fields = body.fields as Array<string | null>;
  session.lastBoundaryBuild = { index };
}

export function seedBoundary(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const waypoints = (body.waypoints as Pixel[]) || [];
  const controls = waypoints.map((p) => [p.x, p.y] as [number, number]);
  const pixels = controls.length >= 2 ? smoothImagePolyline(controls) : controls;
  const index = view.boundaries?.length ?? 0;
  if (!view.boundaries) view.boundaries = [];
  view.boundaries.push({
    index,
    pixels,
    controls: controls.map((p) => [...p]),
  });
  session.lastBoundaryBuild = { index };
}

export function seedIsotherm(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const waypoints = (body.waypoints as Pixel[]) || [];
  const controls = waypoints.map((p) => [p.x, p.y] as [number, number]);
  const pixels = controls.length >= 2 ? smoothImagePolyline(controls) : controls;
  const index = view.isotherms?.length ?? 0;
  if (!view.isotherms) view.isotherms = [];
  view.isotherms.push({
    index,
    pixels,
    controls: controls.map((p) => [...p]),
    field: body.field != null ? String(body.field) : null,
    temperature_C: body.temperature_C != null ? Number(body.temperature_C) : null,
  });
  session.lastIsothermBuild = { index, removedCount: 0 };
}

export function cycleArrow(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const index = Number(body.contourIndex);
  const arrowIndex = Number(body.arrowIndex ?? body.edgeIndex ?? 0);
  const bc =
    (view.boundaries || []).find((c) => c.index === index) ?? view.boundaries?.[index];
  if (!bc) return;
  const arrows = [...(bc.arrows || [])];
  const cycle = ['?', '→', '←', '↔'];
  const cur = arrows[arrowIndex] || '?';
  const next = cycle[(cycle.indexOf(cur) + 1) % cycle.length];
  while (arrows.length <= arrowIndex) arrows.push('?');
  arrows[arrowIndex] = next;
  bc.arrows = arrows;
}

export function ensureNodeInvariant(
  session: ReviewSession,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const nodeIndex = Number(body.nodeIndex);
  const node = (view.nodes || []).find((n) => (n.nodeIndex ?? n.index) === nodeIndex);
  if (!node?.pixel) return;
  const id = node.invariant || `N${nodeIndex}`;
  if (!(view.invariants || []).some((p) => p.id === id)) {
    if (!view.invariants) view.invariants = [];
    view.invariants.push({
      id,
      label: id,
      pixel: [...node.pixel],
      pointRole: 'invariant',
    });
  }
  node.invariant = id;
  session.lastNodeEnsure = { nodeIndex, id, created: true };
}
