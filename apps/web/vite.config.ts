import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Overridable for the e2e run, which works next to the dev servers without disturbing them.
const WEB_PORT = Number(process.env["WEB_PORT"] ?? 5173);
const API_URL = process.env["API_URL"] ?? "http://127.0.0.1:3000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "src") },
  },
  server: {
    host: "127.0.0.1",
    port: WEB_PORT,
    strictPort: true,
    // Same origin for the browser: no CORS to configure on the API side.
    proxy: { "/api": API_URL },
  },
  test: {
    name: "web",
    environment: "happy-dom",
    include: ["tests/**/*.test.{ts,tsx}"],
    setupFiles: ["tests/setup.ts"],
    // West of UTC, like the API integration tests: a calendar day formatted in local time
    // shows the previous day here, so the bug fails on every machine, not only in the Americas.
    env: { TZ: "America/New_York" },
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: [
        // Composition root: wiring only, exercised by the e2e run.
        "src/main.tsx",
        // Generated or vendored code (contracts from the API, shadcn/ui).
        "src/api/generated/**",
        "src/components/ui/**",
        "src/lib/utils.ts",
      ],
      reporter: ["text-summary"],
      // Checked file by file: a new untested file fails even when the total stays high.
      thresholds: { perFile: true, lines: 60, functions: 60, statements: 60 },
    },
  },
});
