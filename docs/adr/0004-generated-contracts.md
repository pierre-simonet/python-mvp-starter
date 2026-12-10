# 0004 — The web app's contracts are generated from the API's Pydantic schemas

- Status: accepted
- Date: 2026-12-10

## Context

In the TS starter, one zod package was the contract of both the API and the web app: a renamed field broke both builds. With a Python API, the source of truth has to be on the Python side, and the web app must still validate every response at runtime.

## Decision

- The wire schemas (`apps/api/src/api/http/schemas/`) are the source. `uv run poe contracts-gen` builds the OpenAPI document without a database (`api.export_openapi`), writes `contracts/openapi.json`, then generates `apps/web/src/api/generated/contracts.ts`: one zod schema and one type per component (`CategoryDto` → `CategorySchema`, type `CategoryDto`), `z.strictObject` for strict requests, `z.uuid()`, `z.iso.datetime()`, bounds and patterns carried over.
- The generator is ours (`scripts/contracts_gen.py`, standard library): `@hey-api/openapi-ts` needs the TypeScript compiler API, which TypeScript 7 (native) no longer has. Ours handles exactly the JSON Schema subset Pydantic emits and **refuses** anything else rather than producing a looser schema.
- The check compares freshly generated output with the files on disk (not `git diff`: the Stop hook runs on uncommitted trees), in `uv run poe check` and in a harness test.
- Optional fields come out `.nullable().optional()` (Pydantic's `X | None = None`); the API omits absent fields.

## Consequences

- A schema change is one more command (`contracts-gen`), enforced by the checks; `/slice` does it at the route layer.
