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
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const hex = (n: number) => Array.from({ length: n }, () => Math.floor(Math.random() * 16).toString(16)).join("");
  return `${hex(8)}-${hex(4)}-4${hex(3)}-a${hex(3)}-${hex(12)}`;
}
