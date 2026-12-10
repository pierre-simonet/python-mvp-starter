# 0001 — A Python API and a React web app, uv and pnpm workspaces

- Status: accepted
- Date: 2026-12-10

## Context

The starter is the Python sibling of `ts-mvp-starter`: same goal (ship an MVP fast, in a state others can maintain, with an agent doing most of the typing), same principles. The API is Python; the web app stays the TS starter's React app, which already works and is tested.

## Decision

- Python 3.14 for the API, in a uv workspace (`apps/api` is its member, the root holds the dev tools and every tool's configuration in `pyproject.toml`). One lockfile, one `.venv`.
- The web app (`apps/web`) and the browser tests (`e2e/`) in a pnpm workspace, with the TS starter's toolchain (Vite, Vitest, Biome, knip, Playwright).
- One command surface: `uv run poe <task>` (poethepoet); web tasks call pnpm.
- Supply chain: uv `exclude-newer = "24 hours"` and pnpm `minimumReleaseAge: 1440`; `uv audit` and `pnpm audit` after each addition.

## Consequences

- Two toolchains to install (uv, Node + pnpm); preflight checks both.
- Python 3.14 syntax is used freely (PEP 695 generics and aliases, PEP 758 `except A, B:`, `uuid.uuid7()`).
