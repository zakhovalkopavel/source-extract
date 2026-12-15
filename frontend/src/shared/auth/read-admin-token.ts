import { ADMIN_STORAGE_KEYS } from './admin-storage.constants';
import { AdminJwtExpiry } from './admin-jwt-expiry';
import { clearAdminTokens } from './admin-token-refresh';

/** Non-expired access token, or null. Refreshable sessions use `ensureFreshAdminAccessToken`. */
export function readAdminToken(): string | null {
  try {
    const token = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
    if (!token || !token.trim()) {
      return null;
    }
    const trimmed = token.trim();
    const expMs = AdminJwtExpiry.readExpMs(trimmed);
    if (expMs != null && expMs <= Date.now()) {
      const refresh = localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN);
      if (!refresh?.trim()) {
        clearAdminTokens();
      }
      return null;
    }
    return trimmed;
  } catch {
    return null;
  }
}

export function clearExpiredOrInvalidAdminToken(): void {
  clearAdminTokens();
}

export function isAdminAuthenticated(): boolean {
  if (readAdminToken()) {
    return true;
  }
  try {
    return Boolean(localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN)?.trim());
  } catch {
    return false;
  }
}
