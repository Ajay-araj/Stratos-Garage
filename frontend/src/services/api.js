import axios from 'axios';
import useAuthStore from '../store/useAuthStore';

// Accepts https://host, https://host/ and https://host/api/ alike.
function normaliseBaseUrl(url) {
  const trimmed = url.trim().replace(/\/+$/, '');
  return trimmed.endsWith('/api') ? `${trimmed}/` : `${trimmed}/api/`;
}

if (import.meta.env.PROD && !import.meta.env.VITE_API_URL) {
  console.error('VITE_API_URL is not set. Add it in Vercel and redeploy.');
}

export const API_BASE_URL = normaliseBaseUrl(
  import.meta.env.VITE_API_URL || 'http://localhost:8000',
);
export const ADMIN_URL = API_BASE_URL.replace(/api\/$/, 'admin/');

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000, // free hosting can take about a minute to wake up
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// One refresh at a time: refresh tokens are single-use, so parallel calls must share it.
let refreshPromise = null;

function refreshAccessToken() {
  if (!refreshPromise) {
    const { refreshToken, setTokens } = useAuthStore.getState();
    refreshPromise = axios
      .post(`${API_BASE_URL}users/auth/refresh/`, { refresh: refreshToken })
      .then(({ data }) => {
        setTokens(data.access, data.refresh || refreshToken);
        return data.access;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

const NO_REFRESH = /users\/auth\/(login|register|refresh|verify-otp|resend-otp|create-password|forgot-password|reset-password)\//;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config;
    const shouldRefresh =
      error.response?.status === 401 &&
      request &&
      !request._retry &&
      !NO_REFRESH.test(request.url || '') &&
      useAuthStore.getState().refreshToken;

    if (!shouldRefresh) return Promise.reject(error);

    request._retry = true;
    try {
      await refreshAccessToken();
    } catch (refreshError) {
      // Only a rejected token ends the session; a network hiccup must not.
      if (refreshError.response?.status === 401) {
        useAuthStore.getState().logout();
        window.location.assign('/login');
      }
      return Promise.reject(error);
    }
    return api(request);
  },
);

export default api;
