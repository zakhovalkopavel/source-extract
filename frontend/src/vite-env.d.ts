/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_SE_API_URL: string;
  /** Nest API base for admin token refresh (`POST .../admin/auth/refresh`). */
  readonly VITE_API_URL?: string;
  readonly VITE_ALLOWED_HOSTS?: string;
  /** Same-origin path or absolute URL back to the host app. */
  readonly VITE_MAIN_APP_URL?: string;
  /** Host product name shown in the SE header back-link. */
  readonly VITE_MAIN_APP_NAME?: string;
  /** Host logo URL (typically nginx `/brand/...` from the main frontend). */
  readonly VITE_MAIN_APP_LOGO_URL?: string;
  /** Host header mesh/background URL (typically `/brand/mesh-bg.jpg`). */
  readonly VITE_MAIN_APP_HEADER_BG_URL?: string;
  /** Host wordmark font-family CSS value (e.g. "'Anta', sans-serif"). */
  readonly VITE_MAIN_APP_FONT_FAMILY?: string;
  readonly VITE_PORT?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
