import axios, {
  type AxiosError,
  type InternalAxiosRequestConfig,
} from 'axios';
import {
  clearAdminTokens,
  ensureFreshAdminAccessToken,
  forceRefreshAdminAccessToken,
} from '../auth/admin-token-refresh';

type RetryableRequestConfig = InternalAxiosRequestConfig & {
  _retry?: boolean;
};

const baseURL = import.meta.env.VITE_SE_API_URL || '/source-extractor/api/v1';

export const seClient = axios.create({
  baseURL,
  headers: { Accept: 'application/json' },
});

seClient.interceptors.request.use(async (config) => {
  const token = await ensureFreshAdminAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

seClient.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as RetryableRequestConfig | undefined;
    if (error.response?.status !== 401 || !original || original._retry) {
      return Promise.reject(error);
    }

    original._retry = true;
    const accessToken = await forceRefreshAdminAccessToken();
    if (!accessToken) {
      clearAdminTokens();
      return Promise.reject(error);
    }
    original.headers.Authorization = `Bearer ${accessToken}`;
    return seClient(original);
  },
);

export type CommandParam = {
  name: string;
  type: string;
  description?: string;
  default?: unknown;
  required?: boolean;
  choices?: unknown[] | null;
  group?: string;
  advanced?: boolean;
  positional?: boolean;
};

export type CommandSpecDto = {
  id: string;
  title: string;
  description: string;
  family: string;
  adapterId?: string | null;
  params: CommandParam[];
};

export type JobDto = {
  id: string;
  commandId: string;
  state: string;
  log: string[];
  exitCode?: number | null;
  error?: string | null;
};
