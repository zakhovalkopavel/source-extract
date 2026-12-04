import type { ReviewSession } from '../../pages/review/types';
import { GUEST_DRAFT_STORAGE } from './guest-draft-storage.constants';

function draftKey(systemId: string): string {
  return `${GUEST_DRAFT_STORAGE.PREFIX}${systemId}`;
}

function undoKey(systemId: string): string {
  return `${GUEST_DRAFT_STORAGE.UNDO_PREFIX}${systemId}`;
}

export function loadGuestDraft(systemId: string): ReviewSession | null {
  try {
    const raw = sessionStorage.getItem(draftKey(systemId));
    if (!raw) return null;
    return JSON.parse(raw) as ReviewSession;
  } catch {
    return null;
  }
}

export function saveGuestDraft(session: ReviewSession): void {
  try {
    sessionStorage.setItem(draftKey(session.systemId), JSON.stringify(session));
  } catch {
    // Quota / private mode — keep in-memory only.
  }
}

export function loadGuestUndoStack(systemId: string): ReviewSession[] {
  try {
    const raw = sessionStorage.getItem(undoKey(systemId));
    if (!raw) return [];
    const parsed = JSON.parse(raw) as ReviewSession[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function pushGuestUndo(systemId: string, snapshot: ReviewSession): void {
  const stack = loadGuestUndoStack(systemId);
  stack.push(snapshot);
  while (stack.length > GUEST_DRAFT_STORAGE.MAX_UNDO) stack.shift();
  try {
    sessionStorage.setItem(undoKey(systemId), JSON.stringify(stack));
  } catch {
    // ignore
  }
}

export function popGuestUndo(systemId: string): ReviewSession | null {
  const stack = loadGuestUndoStack(systemId);
  const prev = stack.pop() ?? null;
  try {
    sessionStorage.setItem(undoKey(systemId), JSON.stringify(stack));
  } catch {
    // ignore
  }
  return prev;
}

export function guestUndoDepth(systemId: string): number {
  return loadGuestUndoStack(systemId).length;
}
