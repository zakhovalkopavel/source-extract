import { ADMIN_STORAGE_KEYS } from './admin-storage.constants';

export function readAdminToken(): string | null {
  try {
    const token = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
    return token && token.trim() ? token.trim() : null;
  } catch {
    return null;
  }
}

export function isAdminAuthenticated(): boolean {
  return Boolean(readAdminToken());
}
