import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("env", () => {
  it("default api base url", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    vi.resetModules();
    const { API_BASE_URL } = await import("./env");
    expect(API_BASE_URL).toBe("http://localhost:8001");
  });

  it("uses VITE_API_BASE_URL", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8002/");
    vi.resetModules();
    const { API_BASE_URL } = await import("./env");
    expect(API_BASE_URL).toBe("http://localhost:8002");
  });
});
