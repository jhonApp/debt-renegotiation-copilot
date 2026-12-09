// Browser storage holds only ids and the debug toggle (AC-15): never message text, money values
// or decisions.
export const KEYS = {
  manager: "mw.manager_id",
  customer: "mw.customer_id",
  session: "mw.session_id",
  debug: "mw.debug",
} as const;

export function readSession(key: string, store: Storage = window.sessionStorage): string | null {
  try {
    return store.getItem(key);
  } catch {
    return null;
  }
}

export function writeSession(key: string, value: string, store: Storage = window.sessionStorage): void {
  try {
    store.setItem(key, value);
  } catch {
    // storage unavailable: the app works without persistence
  }
}

export function readDebug(store: Storage = window.localStorage): boolean {
  try {
    return store.getItem(KEYS.debug) === "true";
  } catch {
    return false;
  }
}

export function writeDebug(on: boolean, store: Storage = window.localStorage): void {
  try {
    store.setItem(KEYS.debug, on ? "true" : "false");
  } catch {
    // ignore
  }
}

export function newSessionId(): string {
  if (typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // randomUUID needs a secure context; getRandomValues works everywhere.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
