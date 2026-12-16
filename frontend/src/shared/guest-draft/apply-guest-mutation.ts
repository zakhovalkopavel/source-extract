import type { ReviewSession } from '../../pages/review/types';
import { correctGuestAxis } from './guest-axis-correct';
import { cloneSession } from './clone-session';
import { guestUndoDepth, pushGuestUndo, saveGuestDraft } from './guest-draft-storage';
import {
  addInvariant,
  addPoint,
  cycleArrow,
  deleteCurve,
  deleteInvariant,
  deletePointsBatch,
  ensureNodeInvariant,
  moveCorner,
  moveInvariant,
  moveNode,
  movePoint,
  seedBoundary,
  seedIsotherm,
  seedLiquidus,
  updateBoundary,
  updateInvariant,
  updateIsotherm,
} from './guest-mutation-ops';

const SKIP_OPS = new Set([
  'points/join',
  'points/clear-unused',
  'points/normalize',
  'invariants/reposition',
]);

/**
 * Apply a review mutation path locally (guest session). Persists to sessionStorage.
 */
export function applyGuestMutation(
  session: ReviewSession,
  path: string,
  body: unknown = {},
  method: 'POST' | 'DELETE' = 'POST',
): ReviewSession {
  const snapshot = cloneSession(session);
  pushGuestUndo(session.systemId, snapshot);

  const next = cloneSession(session);
  const payload = (body ?? {}) as Record<string, unknown>;
  const normalized = path.replace(/^\//, '');

  if (method === 'DELETE' && normalized.startsWith('invariants/')) {
    deleteInvariant(next, decodeURIComponent(normalized.slice('invariants/'.length)));
  } else if (normalized === 'axes/y-tick') {
    const pixel = payload.pixel as { x: number; y: number };
    correctGuestAxis(
      next,
      pixel,
      Number(payload.temperature_C),
      Number(payload.composition_wt ?? 0),
    );
  } else if (normalized === 'points/move') movePoint(next, payload);
  else if (normalized === 'invariants/move') moveInvariant(next, payload);
  else if (normalized === 'nodes/move') moveNode(next, payload);
  else if (normalized === 'calibration/corners/move') moveCorner(next, payload);
  else if (normalized === 'points/delete-batch') deletePointsBatch(next, payload);
  else if (
    normalized === 'boundaries/delete' ||
    normalized === 'isotherms/delete' ||
    normalized === 'liquidus/delete'
  ) {
    deleteCurve(next, normalized, payload);
  } else if (normalized === 'points/add') addPoint(next, payload);
  else if (normalized === 'invariants') addInvariant(next, payload);
  else if (normalized.startsWith('invariants/')) {
    updateInvariant(
      next,
      decodeURIComponent(normalized.slice('invariants/'.length)),
      payload,
    );
  } else if (normalized === 'isotherms/update') updateIsotherm(next, payload);
  else if (normalized === 'boundaries/update') updateBoundary(next, payload);
  else if (normalized === 'boundaries') seedBoundary(next, payload);
  else if (normalized === 'isotherms') seedIsotherm(next, payload);
  else if (normalized === 'liquidus') seedLiquidus(next, payload);
  else if (normalized === 'arrows/cycle') cycleArrow(next, payload);
  else if (normalized === 'nodes/ensure-invariant') ensureNodeInvariant(next, payload);
  else if (SKIP_OPS.has(normalized)) {
    next.lastAddNote = `Guest mode skipped server op: ${normalized}`;
  } else {
    throw new Error(`Guest edit not supported for ${normalized}`);
  }

  next.persistence = 'guest';
  next.undoDepth = guestUndoDepth(next.systemId);
  next.validation = { ...(next.validation || {}), canConfirm: false };
  saveGuestDraft(next);
  return next;
}
