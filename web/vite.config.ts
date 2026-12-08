import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// WEB_PORT comes from the session's env file (never the shared default).
const port = Number(process.env.WEB_PORT ?? 5174);

export default defineConfig({
  plugins: [react()],
  server: { port },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
