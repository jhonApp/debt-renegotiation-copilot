import { describe, expect, it } from "vitest";
import { KEYS, newSessionId, readDebug, writeDebug, writeSession } from "./storage";

describe("storage", () => {
  it("stores only ids and the debug toggle", () => {
    writeSession(KEYS.manager, "mgr-001");
    writeSession(KEYS.customer, "cus-001");
    writeSession(KEYS.session, newSessionId());
    writeDebug(true);
    expect(Object.keys(window.sessionStorage).sort()).toEqual(
      [KEYS.customer, KEYS.manager, KEYS.session].sort(),
    );
    expect(Object.keys(window.localStorage)).toEqual([KEYS.debug]);
    expect(readDebug()).toBe(true);
    expect(window.localStorage.getItem(KEYS.debug)).toBe("true");
  });

  it("session ids are uuids", () => {
    expect(newSessionId()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/);
  });

  it("session ids stay v4 uuids without randomUUID (insecure context)", () => {
    const original = crypto.randomUUID;
    Object.defineProperty(crypto, "randomUUID", { value: undefined, configurable: true });
    try {
      const a = newSessionId();
      const b = newSessionId();
      expect(a).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
      expect(a).not.toBe(b);
    } finally {
      Object.defineProperty(crypto, "randomUUID", { value: original, configurable: true });
    }
  });
});
