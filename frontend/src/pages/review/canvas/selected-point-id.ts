import type { Hit, SessionView } from '../types';
import { viewInvariants } from './viewInvariants';

const CURVE_MARK = { liquidus: 'L', boundary: 'B', isotherm: 'I' } as const;

/** Discussable id for a selected point, node, or curve. */
export function selectedPointId(hit: Hit, view?: SessionView): string {
  if (hit.kind === 'invariant') return hit.id;
  if (hit.kind === 'node') {
    const node = (view?.nodes || []).find((row) => (row.nodeIndex ?? row.index) === hit.index);
    const named = node?.label || node?.id;
    return named ? String(named) : `N${hit.index}`;
  }
  if (hit.kind === 'frame') return `F${hit.index}`;
  if (hit.kind === 'field') return hit.name;
  if (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus') {
    const mark = `${CURVE_MARK[hit.kind]}${hit.index}`;
    return hit.pointIndex == null ? mark : `${mark}.${hit.pointIndex}`;
  }
  return hit.kind;
}

/** Image pixel of a selected point, when the hit names one. */
export function selectedPointPixel(hit: Hit, view?: SessionView): [number, number] | null {
  if (!view) return null;
  if (hit.kind === 'invariant') {
    const inv = viewInvariants(view).find((row) => row.id === hit.id);
    return asPixel(inv?.pixel);
  }
  if (hit.kind === 'node') {
    const node = (view.nodes || []).find((row) => (row.nodeIndex ?? row.index) === hit.index);
    return asPixel(node?.pixel);
  }
  if (hit.kind === 'frame') return asPixel(view.cornersImage?.[hit.index]);
  if (hit.pointIndex == null) return null;
  if (hit.kind === 'liquidus') {
    const branch = (view.liquidus || []).find((row) => row.index === hit.index);
    return asPixel((branch?.handles || branch?.pixels || [])[hit.pointIndex]);
  }
  if (hit.kind === 'boundary') {
    const branch = (view.boundaries || []).find((row) => row.index === hit.index);
    return asPixel(branch?.pixels?.[hit.pointIndex]);
  }
  if (hit.kind === 'isotherm') {
    const branch = (view.isotherms || []).find((row) => row.index === hit.index);
    return asPixel(branch?.controls?.[hit.pointIndex]);
  }
  return null;
}

function asPixel(point: number[] | undefined): [number, number] | null {
  if (!point || point.length < 2) return null;
  return [Number(point[0]), Number(point[1])];
}
