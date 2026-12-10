// E2E: the API (port 3100, app_e2e database) and the web app (port 5174) run on their own,
// without touching the dev servers (3000/5173), the dev data (app) or the integration tests
// (app_test): `uv run poe e2e` can run while pytest does.

import { defineConfig, devices } from "@playwright/test";

const E2E_DATABASE_URL =
  process.env["DATABASE_URL_E2E"] ?? "postgresql://app:app@127.0.0.1:5432/app_e2e";

export default defineConfig({
  testDir: "e2e",
  // Migrates app_e2e before the API starts.
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: false,
  forbidOnly: true,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:5174",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run --no-sync python -m api.main",
      url: "http://127.0.0.1:3100/api/health",
      // The API reads only its environment (no .env): e2e runs never call Claude nor the
      // embeddings service. Mock those routes with page.route().
      env: {
        DATABASE_URL: E2E_DATABASE_URL,
        PORT: "3100",
        LOG_LEVEL: "warning",
        ANTHROPIC_API_KEY: "",
        EMBEDDINGS_URL: "",
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "pnpm --filter web dev",
      url: "http://127.0.0.1:5174",
      env: { WEB_PORT: "5174", API_URL: "http://127.0.0.1:3100" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
