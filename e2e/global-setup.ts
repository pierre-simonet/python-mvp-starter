// Playwright globalSetup: migrates the app_e2e database before the API starts.

import { execFileSync } from "node:child_process";

export default function setup(): void {
  const databaseUrl =
    process.env["DATABASE_URL_E2E"] ?? "postgresql://app:app@127.0.0.1:5432/app_e2e";
  try {
    execFileSync(
      "uv",
      ["run", "--no-sync", "python", "-m", "alembic", "-c", "pyproject.toml", "upgrade", "head"],
      { env: { ...process.env, DATABASE_URL: databaseUrl }, stdio: "pipe", windowsHide: true },
    );
  } catch (error) {
    throw new Error("Migrating app_e2e failed: is PostgreSQL up? Run `uv run poe db-up`.", {
      cause: error,
    });
  }
}
