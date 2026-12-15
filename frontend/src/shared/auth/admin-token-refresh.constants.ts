/** Proactive Nest admin access-token refresh (before JWT expiry / 401). */
export const ADMIN_TOKEN_REFRESH = {
  /** How often to check whether the access token needs rotation. */
  TICK_INTERVAL_MS: 60_000,
  /** Refresh when fewer than this many ms remain on the access token. */
  LEAD_MS: 120_000,
} as const;
