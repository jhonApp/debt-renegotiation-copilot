import "@testing-library/jest-dom/vitest";
import { afterEach } from "vitest";

afterEach(async () => {
  if (typeof window === "undefined") return; // node-environment tests
  const { cleanup } = await import("@testing-library/react");
  cleanup();
  window.sessionStorage.clear();
  window.localStorage.clear();
});
