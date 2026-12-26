import type { FigureReviewStatus } from './figure-types';

export function figureReviewStatusLabel(status: FigureReviewStatus | undefined): string {
  if (status === 'confirmed') return 'confirmed';
  if (status === 'edited') return 'edited, not confirmed';
  if (status === 'confirmed-edited') return 'confirmed, then edited';
  return 'not confirmed';
}
