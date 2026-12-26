import type { FigureCurve, FigureMark, FigureSession } from './figure-types';

const PREFIX = 'se-figure-guest:';

export type GuestUndoSnapshot = {
  marks: FigureMark[];
  curves: FigureCurve[];
};

export function loadGuestFigure(figureId: string): FigureSession | null {
  const raw = sessionStorage.getItem(`${PREFIX}${figureId}`);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as FigureSession;
  } catch {
    return null;
  }
}

export function saveGuestFigure(session: FigureSession): void {
  sessionStorage.setItem(`${PREFIX}${session.figureId}`, JSON.stringify(session));
}

export function guestUndoKey(figureId: string): string {
  return `${PREFIX}undo:${figureId}`;
}

export function loadGuestUndo(figureId: string): GuestUndoSnapshot[] {
  const raw = sessionStorage.getItem(guestUndoKey(figureId));
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw) as Array<GuestUndoSnapshot | FigureMark[]>;
    return parsed.map((item) =>
      Array.isArray(item) ? { marks: item, curves: [] } : item,
    );
  } catch {
    return [];
  }
}

export function saveGuestUndo(figureId: string, stack: GuestUndoSnapshot[]): void {
  sessionStorage.setItem(guestUndoKey(figureId), JSON.stringify(stack.slice(-50)));
}
