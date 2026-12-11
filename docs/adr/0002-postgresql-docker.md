# 0002 — PostgreSQL 18 in Docker, one database per use

- Status: accepted
- Date: 2026-12-10

## Context

The same database everywhere (Windows included), real constraints in tests, and no test run that destroys the developer's data.

## Decision

- The official `postgres:18-bookworm` image in Docker Compose, published on 127.0.0.1:5432 only; the Compose project takes the folder name, so each project gets its own volume.
- Three databases: `app` (dev), `app_test` (pytest integration tests), `app_e2e` (Playwright). The TS starter shared `app_test` between pytest and e2e, which could not run together; now they can.
- Extensions (`pg_trgm`) are enabled by the first migration, not by the Docker init script, so the schema is reproducible on any PostgreSQL.
- `uuidv7()` as the key default; the app generates UUID v7 itself (`uuid.uuid7()`), so ids sort by creation in the index (the TS starter generated v4 while the database said v7).
- 2026-12-11: the image was `pgvector/pgvector:pg18` until the local embeddings were removed; nothing uses vectors any more.

## Consequences

- Docker Desktop is required; `uv run poe db-up` starts it when needed and names whoever holds port 5432.
