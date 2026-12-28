import axios from "axios";

const BACKEND_URL = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
export const API = `${BACKEND_URL}/api`;

const TOKEN_KEY = "taskpay_session_token";

export function getSessionToken() {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setSessionToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage failures (private mode / blocked storage).
  }
}

export function clearSessionToken() {
  setSessionToken(null);
}

export function consumeAuthResponse(data) {
  if (!data || typeof data !== "object") {
    return data;
  }
  const { session_token: sessionToken, ...user } = data;
  if (sessionToken) {
    setSessionToken(sessionToken);
  }
  return user;
}

function requestUrl(config) {
  const url = config?.url || "";
  if (url.startsWith("http://") || url.startsWith("https://")) {
    return url;
  }
  const base = config?.baseURL || "";
  return `${base}${url}`;
}

function isBackendRequest(config) {
  const url = requestUrl(config);
  if (!BACKEND_URL) {
    return url.startsWith("/api") || url.includes("/api/");
  }
  return url.startsWith(BACKEND_URL);
}

axios.defaults.withCredentials = true;

function setAuthHeader(config, token) {
  if (!config.headers) {
    config.headers = {};
  }
  if (typeof config.headers.set === "function") {
    config.headers.set("Authorization", `Bearer ${token}`);
  } else {
    config.headers.Authorization = `Bearer ${token}`;
  }
}

function bearerFromConfig(config) {
  const headers = config?.headers;
  if (!headers) {
    return null;
  }
  const value = typeof headers.get === "function"
    ? (headers.get("Authorization") || headers.get("authorization") || "")
    : (headers.Authorization || headers.authorization || "");
  if (typeof value === "string" && value.toLowerCase().startsWith("bearer ")) {
    return value.slice(7).trim();
  }
  return null;
}

axios.interceptors.request.use((config) => {
  const token = getSessionToken();
  if (token && isBackendRequest(config)) {
    setAuthHeader(config, token);
  }
  return config;
});

axios.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const url = requestUrl(error.config || {});
    const isAuthAttempt = url.includes("/auth/login") || url.includes("/auth/register");
    if (status === 401 && !isAuthAttempt) {
      const sentToken = bearerFromConfig(error.config);
      const currentToken = getSessionToken();
      // Only drop the stored token when this failed request used it.
      // A login that finished while an older /auth/me was in flight must keep the new token.
      if (sentToken && currentToken && sentToken === currentToken) {
        clearSessionToken();
      }
    }
    return Promise.reject(error);
  },
);
