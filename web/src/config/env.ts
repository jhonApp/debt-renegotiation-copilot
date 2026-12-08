// API location and timing. VITE_API_BASE_URL is fixed at build time (web/Dockerfile build arg).
const raw = import.meta.env.VITE_API_BASE_URL as string | undefined;

export const API_BASE_URL: string = (raw && raw.length > 0 ? raw : "http://localhost:8001").replace(
  /\/+$/,
  "",
);
export const REQUEST_TIMEOUT_MS = 15_000;
export const MAX_MESSAGE_LENGTH = 4000;
export const MAX_NOTE_LENGTH = 500;
