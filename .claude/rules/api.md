---
paths:
  - "apps/api/**/*.py"
---

# API: FastAPI, SQLAlchemy Core, PostgreSQL

## Layers (import-linter checks them: `uv run poe arch`)

- `domain/`: records, value objects, rules as pure functions. Standard library only (an architecture test lists the allowed modules), no I/O.
- `application/`: one use case per file, a frozen dataclass with `__call__`, depending on ports (`Protocol`) and on `Clock` / `IdGenerator`. No framework, no driver.
- `infrastructure/`: the adapters (SQLAlchemy, Claude, system). Never imports `http`, `config` or `main`: values come in as arguments.
- `http/`: routes and wire schemas, HTTP <-> use case translation, no business logic. `main.py` wires everything (composition root).

## Routes (`http/routes/`)

- One router factory per module (`category_routes(*, create_category, list_categories, logger)`), included by `build_app`. Its dependencies are use cases, never a repository or the database.
- Request bodies are `StrictRequest` (unknown field → 400); responses are `WireModel` (camelCase on the wire) and declared as the return type, so nothing else leaks out.
- An instant on the wire is `UtcDatetime` (`http/schemas/wire.py`), never `datetime` or `AwareDatetime`: PostgreSQL returns timestamptz in the session time zone, and the web's zod refuses an offset.
- A `Result` error becomes a problem through an exhaustive `match` + `assert_never`, raised as `ProblemError(status, title, detail)`. 400 = invalid shape (automatic), 404 = missing, 409 = conflict, 422 = business rule. Declare them: `responses=problem_responses(400, 409, 422)`.
- The wire schema checks the shape; the domain owns the rule. Reuse the domain's constants (`max_length=CATEGORY_NAME_MAX_LENGTH`), never copy them.
- Every exposed list has a limit, and its schema a `max_length`.
- After changing a schema or a route: `uv run poe contracts-gen` (OpenAPI + the web app's zod). The Stop hook fails while it is stale.

## Logs and health

- Log with the injected `logger` (structlog): every line carries the `request_id` the client sees in `x-request-id`, even from a worker thread.
- One `info` line per business event (`logger.info("category created", category_id=…, kind=…)`), identifiers and closed values only. Never free text a user typed, personal data, prompts, model answers, secrets.
- `warning` for an expected failure worth seeing, `logger.exception(...)` for the unexpected (the middleware does it for 500s).
- A dependency the app runs without goes in `optional_checks` (`main.py`): only a database outage turns `/api/health` into a 503.

## Persistence (`infrastructure/`)

- SQLAlchemy Core on the tables of `infrastructure/db/tables.py`; `text()` only for what Core cannot express, always with bound parameters, never an f-string with input.
- Row → domain conversion in the adapter, with a guard on constrained text (`is_category_kind`). Shared conversions in `infrastructure/db/columns.py`, never copied.
- Uniqueness: a database constraint + `on_conflict_do_nothing(index_elements=[...])` with the exact conflict target, plus `.returning(table.c.id)`: no row back means the conflict happened (`rowcount` stays -1 on an INSERT under SQLAlchemy 2.1). Never a check before the insert.
- `timestamptz` and `uuid` everywhere; amounts as `bigint` minor units + `char(3)` currency.

## Tests

- Use cases: the in-memory fake (`tests/support/`). Repository ports: a contract suite in `tests/support/contracts/` (a class not named `Test…`), subclassed once for the fake (unit) and once for the adapter (`integration/`, with the `clean_engine` fixture). The integration file adds only the database-only cases.
- Exception: a read-only port over a table another module writes has no contract suite; its integration test seeds the table through the writing module's port.
