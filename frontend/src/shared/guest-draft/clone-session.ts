import type { ReviewSession } from '../../pages/review/types';

export function cloneSession(session: ReviewSession): ReviewSession {
  return JSON.parse(JSON.stringify(session)) as ReviewSession;
}
