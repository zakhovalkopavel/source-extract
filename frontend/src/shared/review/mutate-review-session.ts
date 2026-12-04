import type { ReviewSession } from '../../pages/review/types';
import { seClient } from '../api/se-client';
import { applyGuestMutation } from '../guest-draft/apply-guest-mutation';

export function isGuestSession(session: ReviewSession): boolean {
  return session.persistence === 'guest';
}

/** POST (or DELETE) a review session mutation — server for admin, local for guest. */
export async function mutateReviewSession(
  session: ReviewSession,
  path: string,
  body?: unknown,
  method: 'POST' | 'DELETE' = 'POST',
): Promise<ReviewSession> {
  if (isGuestSession(session)) {
    return applyGuestMutation(session, path, body, method);
  }
  const url = `/review/sessions/${session.id}${path.startsWith('/') ? path : `/${path}`}`;
  if (method === 'DELETE') {
    const res = await seClient.delete(url);
    return res.data as ReviewSession;
  }
  const res = await seClient.post(url, body ?? {});
  return res.data as ReviewSession;
}
