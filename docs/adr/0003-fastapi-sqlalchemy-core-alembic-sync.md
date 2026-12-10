# 0003 — FastAPI, SQLAlchemy Core, Alembic, psycopg 3, synchronous

- Status: accepted
- Date: 2026-12-10

## Context

The TS starter uses Fastify, Kysely (typed SQL builder) and kysely-codegen. The Python port needs the same properties: explicit SQL, a typed contract on the wire, migrations with a drift check.

## Decision

- **FastAPI + Pydantic v2** for HTTP: strict request schemas (`extra="forbid"`), response schemas from the return annotation, an OpenAPI document for free. Request validation answers 400 (the contract), not FastAPI's default 422, which means a broken business rule here.
- **SQLAlchemy 2 Core**, not the ORM: the domain stays plain frozen dataclasses, the adapters map rows explicitly. The schema lives in `infrastructure/db/tables.py`.
- **Alembic** autogenerates a migration from `tables.py` (reviewed by hand: it misses CHECK constraints); `alembic check` is the drift gate, run by the integration tests (with a full downgrade/upgrade round trip) and by the preflight.
- **psycopg 3**, `hide_parameters=True`: an error never carries the row's values.
- **Synchronous handlers.** FastAPI runs `def` routes in its thread pool and copies the context variables, so the request ID follows every log line. Reasons: simpler code and tests (no event loop in tests), no forgotten `await`, and psycopg's async mode refuses Windows' default event loop. Fan-out (several Claude calls) uses `map_settled`, a bounded thread pool that copies the request context into each worker.

## Consequences

- A thread per in-flight request: plenty for an MVP. Moving to async later means async adapters and `AsyncAnthropic`, behind the same ports.
