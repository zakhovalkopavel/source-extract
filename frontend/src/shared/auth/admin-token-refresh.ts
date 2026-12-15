import axios from 'axios';
import { ADMIN_STORAGE_KEYS } from './admin-storage.constants';
import { ADMIN_TOKEN_REFRESH } from './admin-token-refresh.constants';
import { AdminJwtExpiry } from './admin-jwt-expiry';

type AdminTokenPair = {
  accessToken: string;
  refreshToken: string;
};

const nestApiBase = import.meta.env.VITE_API_URL ?? '/api/v1';

let refreshInFlight: Promise<string | null> | null = null;

export function clearAdminTokens(): void {
  try {
    localStorage.removeItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
    localStorage.removeItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN);
  } catch {
    /* ignore */
  }
}

function storeAdminTokens(pair: AdminTokenPair): void {
  localStorage.setItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN, pair.accessToken);
  localStorage.setItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN, pair.refreshToken);
}

async function refreshAccessToken(): Promise<string | null> {
  let refreshToken: string | null = null;
  try {
    refreshToken = localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN);
  } catch {
    return null;
  }
  if (!refreshToken) {
    return null;
  }
  try {
    const { data } = await axios.post<AdminTokenPair>(
      `${nestApiBase}/admin/auth/refresh`,
      { refreshToken },
      { headers: { 'Content-Type': 'application/json' } },
    );
    storeAdminTokens(data);
    return data.accessToken;
  } catch {
    clearAdminTokens();
    return null;
  }
}

function rotateAccessToken(): Promise<string | null> {
  if (!refreshInFlight) {
    refreshInFlight = refreshAccessToken().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

/** Force refresh-token rotation (used after a Nest/SE 401). */
export async function forceRefreshAdminAccessToken(): Promise<string | null> {
  let refreshToken: string | null = null;
  try {
    refreshToken = localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN);
  } catch {
    return null;
  }
  if (!refreshToken) {
    clearAdminTokens();
    return null;
  }
  return rotateAccessToken();
}

/** Return a usable Nest admin access token, refreshing when near or past expiry. */
export async function ensureFreshAdminAccessToken(): Promise<string | null> {
  let accessToken: string | null = null;
  let refreshToken: string | null = null;
  try {
    accessToken = localStorage.getItem(ADMIN_STORAGE_KEYS.ACCESS_TOKEN);
    refreshToken = localStorage.getItem(ADMIN_STORAGE_KEYS.REFRESH_TOKEN);
  } catch {
    return null;
  }
  if (
    accessToken &&
    AdminJwtExpiry.isFreshEnough(accessToken, ADMIN_TOKEN_REFRESH.LEAD_MS)
  ) {
    return accessToken;
  }
  if (refreshToken) {
    return rotateAccessToken();
  }
  if (accessToken && AdminJwtExpiry.isFreshEnough(accessToken, 0)) {
    return accessToken;
  }
  clearAdminTokens();
  return null;
}
