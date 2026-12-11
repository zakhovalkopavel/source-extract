import { ADMIN_STORAGE_KEYS } from './admin-storage.constants';

/** Decode JWT payload without verifying the signature (client UX only). */
function readJwtExpMs(token: string): number | null {
  try {
    const part = token.split('.')[1];
    if (!part) return null;
    const json = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
    const payload = JSON.parse(json) as { exp?: number };
    return typeof payload.exp === 'number' ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

function clearAdminToken(): void {
  try {
    localStorage.removeItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
  } catch {
    /* ignore */
  }
}

export function readAdminToken(): string | null {
  try {
    const token = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
    if (!token || !token.trim()) return null;
    const trimmed = token.trim();
    const expMs = readJwtExpMs(trimmed);
    // Expired or unreadable → treat as logged out so guest open still works.
    if (expMs != null && expMs <= Date.now()) {
      clearAdminToken();
      return null;
    }
    return trimmed;
  } catch {
    return null;
  }
}

export function clearExpiredOrInvalidAdminToken(): void {
  clearAdminToken();
}

export function isAdminAuthenticated(): boolean {
  return Boolean(readAdminToken());
}
