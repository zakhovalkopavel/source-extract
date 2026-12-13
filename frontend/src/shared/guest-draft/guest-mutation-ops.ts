import { LIQUIDUS_POINT_RADIUS_PX } from '../../pages/review/canvas/freezing-curve';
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
  if (kind === 'liquidus') {
    if (!view.liquidus) view.liquidus = [];
    return view.liquidus;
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
    handles?: number[][];
  }>;
  const curve = list.find((c) => c.index === index) ?? list[index];
  if (!curve || !Number.isFinite(pointIndex) || !pixel) return;
  curve.pixels = setPixel(curve.pixels, pointIndex, pixel);
  curve.controls = setPixel(curve.controls, pointIndex, pixel);
  if (kind === 'liquidus') {
    const previous = curve.handles?.[pointIndex];
    curve.handles = setPixel(curve.handles, pointIndex, pixel);
    if (previous) moveSharedLiquidusHandles(view.liquidus || [], previous, pixel);
  }
}

function moveSharedLiquidusHandles(
  liquidus: Array<{ handles?: number[][]; pixels?: number[][] }>,
  previous: number[],
  pixel: Pixel,
): void {
  for (const branch of liquidus) {
    const handles = branch.handles || [];
    handles.forEach((handle, index) => {
      if (!handle || handle.length < 2) return;
      const gap = Math.hypot(handle[0] - previous[0], handle[1] - previous[1]);
      if (gap > LIQUIDUS_POINT_RADIUS_PX) return;
      handles[index] = [pixel.x, pixel.y];
    });
    branch.handles = handles;
  }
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
  const invIds = new Set<string>();
  const nodeIdxs = new Set<number>();
  const byContour = new Map<string, { kind: string; index: number; points: Set<number> }>();

  for (const item of items) {
    const type = String(item.type || '');
    const kind = String(item.contourKind || item.kind || '');
    if (type === 'invariant' || kind === 'invariant' || item.pointId) {
      const id = String(item.pointId || item.id || '');
      if (id) invIds.add(id);
      continue;
    }
    if (type === 'node' || kind === 'node') {
      const nodeIndex = Number(item.nodeIndex ?? item.index);
      if (Number.isFinite(nodeIndex)) nodeIdxs.add(nodeIndex);
      continue;
    }
    const index = Number(item.contourIndex ?? item.index);
    const pointIndex = Number(item.pointIndex);
    if (!Number.isFinite(index) || !Number.isFinite(pointIndex)) continue;
    const contourKind = kind || 'boundary';
    const key = `${contourKind}:${index}`;
    const bucket = byContour.get(key) || {
      kind: contourKind,
      index,
      points: new Set<number>(),
    };
    bucket.points.add(pointIndex);
    byContour.set(key, bucket);
  }

  if (invIds.size) {
    view.invariants = (view.invariants || []).filter((p) => !invIds.has(p.id));
    view.points = (view.points || []).filter((p) => !invIds.has(p.id));
    const draft = session.draft as { invariantPoints?: Array<{ id: string }> } | undefined;
    if (draft?.invariantPoints) {
      draft.invariantPoints = draft.invariantPoints.filter((p) => !invIds.has(p.id));
    }
  }
  if (nodeIdxs.size) {
    view.nodes = (view.nodes || []).filter(
      (n) => !nodeIdxs.has(Number(n.nodeIndex ?? n.index)),
    );
  }

  const contours = [...byContour.values()].sort((a, b) => b.index - a.index);
  for (const { kind, index, points } of contours) {
    const list = contourList(view, kind) as Array<{
      index: number;
      pixels?: number[][];
      controls?: number[][];
    }>;
    const curvePos = list.findIndex((c) => c.index === index);
    const curve = curvePos >= 0 ? list[curvePos] : list[index];
    if (!curve) continue;
    const handleSource = curve.handles || curve.pixels || [];
    const remainHandles = handleSource.filter((_, i) => !points.has(i));
    const remain = curve.handles ? remainHandles : (curve.pixels || []).filter((_, i) => !points.has(i));
    if (remain.length < 2) {
      const removeAt = curvePos >= 0 ? curvePos : index;
      if (removeAt >= 0 && removeAt < list.length) list.splice(removeAt, 1);
      list.forEach((c, i) => {
        c.index = i;
      });
      if (kind === 'liquidus') {
        const draft = session.draft as { liquidus?: unknown[] } | undefined;
        if (draft?.liquidus && removeAt >= 0 && removeAt < draft.liquidus.length) {
          draft.liquidus.splice(removeAt, 1);
        }
      }
      continue;
    }
    if (kind !== 'liquidus' || !curve.handles) curve.pixels = remain;
    if (curve.handles) curve.handles = remainHandles;
    curve.controls = (curve.controls || []).filter((_, i) => !points.has(i));
    if (kind === 'liquidus') {
      const draft = session.draft as { liquidus?: Array<{ points?: unknown[] }> } | undefined;
      const branch = draft?.liquidus?.[index];
      if (branch?.points) {
        branch.points = branch.points.filter((_, i) => !points.has(i));
      }
    }
  }
}

export function deleteCurve(
  session: ReviewSession,
  path: string,
  body: Record<string, unknown>,
): void {
  const view = ensureView(session);
  const index = Number(body.contourIndex);
  if (path.includes('liquidus')) {
    const list = view.liquidus || [];
    if (!Number.isFinite(index) || index < 0 || index >= list.length) {
      throw new Error(`Liquidus index ${index} out of range`);
    }
    view.liquidus = list
      .filter((c) => c.index !== index)
      .map((c, i) => ({ ...c, index: i }));
    const draft = session.draft as { liquidus?: unknown[] } | undefined;
    if (draft?.liquidus) {
      draft.liquidus = draft.liquidus.filter((_, i) => i !== index);
    }
    return;
  }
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
    handles?: number[][];
  }>;
  const curve = list.find((c) => c.index === index) ?? list[index];
  if (!curve || !pixel) return;
  const pt = [pixel.x, pixel.y];
  if (kind === 'liquidus') {
    insertLiquidusAnchor(curve, pt);
    return;
  }
  curve.pixels = [...(curve.pixels || []), pt];
  curve.controls = [...(curve.controls || []), pt];
}

function insertLiquidusAnchor(
  curve: { pixels?: number[][]; handles?: number[][] },
  point: number[],
): void {
  const handles = [...(curve.handles || [])];
  const insertAt = liquidusInsertIndex(handles, point);
  handles.splice(insertAt, 0, point);
  curve.handles = handles;
  const pixels = [...(curve.pixels || [])];
  if (insertAt === 0) pixels.unshift(point);
  else if (insertAt >= handles.length - 1) pixels.push(point);
  else {
    let nearest = 0;
    let best = Number.POSITIVE_INFINITY;
    pixels.forEach((pixel, index) => {
      const gap = Math.hypot(pixel[0] - point[0], pixel[1] - point[1]);
      if (gap < best) {
        best = gap;
        nearest = index;
      }
    });
    pixels.splice(nearest + 1, 0, point);
  }
  curve.pixels = pixels;
}

function liquidusInsertIndex(handles: number[][], point: number[]): number {
  if (handles.length < 2) return handles.length;
  const order = handles
    .map((handle, index) => ({ index, gap: Math.hypot(handle[0] - point[0], handle[1] - point[1]) }))
    .sort((left, right) => left.gap - right.gap);
  const nearest = order[0].index;
  const second = order[1].index;
  if (betweenAnchors(point, handles[nearest], handles[second])) return Math.max(nearest, second);
  if (nearest === 0) return 0;
  if (nearest === handles.length - 1) return handles.length;
  return second < nearest ? nearest + 1 : nearest;
}

function betweenAnchors(point: number[], start: number[], end: number[]): boolean {
  const dx = end[0] - start[0];
  const dy = end[1] - start[1];
  const span = dx * dx + dy * dy;
  if (span <= 1e-9) return false;
  const along = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / span;
  return along > 0 && along < 1;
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

export function seedLiquidus(session: ReviewSession, body: Record<string, unknown>): void {
  const view = ensureView(session);
  const waypoints = (body.waypoints as Pixel[]) || [];
  const pixels = waypoints.map((p) => [p.x, p.y] as [number, number]);
  const index = view.liquidus?.length ?? 0;
  if (!view.liquidus) view.liquidus = [];
  view.liquidus.push({
    index,
    pixels,
    handles: pixels.map((p) => [...p]),
  });
  session.lastLiquidusBuild = {
    index,
    kind: body.kind != null ? String(body.kind) : undefined,
    phase: body.phase != null ? String(body.phase) : undefined,
  };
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
