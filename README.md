# Python MVP Starter

A Python API (FastAPI, SQLAlchemy Core, PostgreSQL) and a React web app for an MVP, built with Claude Code and a harness that keeps the agent on track: conventions, hooks, review and skills. It is the Python sibling of `ts-mvp-starter`: same principles, same harness, same web app.

`category` (cash flow categories, create + list) is the reference slice, from migration to screen. Copy it for a new module (`/slice`), then remove it with the checklist in `/slice` § 7 if the subject doesn't need it.

## Contents

- [Using this template](#using-this-template)
- [Getting started](#getting-started)
- [Structure](#structure)
- [Adding a feature](#adding-a-feature)
- [Claude Code harness](#claude-code-harness)
- [Tests and how they are enforced](#tests-and-how-they-are-enforced)
- [Observability](#observability)
- [Claude Code with an API key](#claude-code-with-an-api-key)
- [Stack and why](#stack-and-why)
- [Local embeddings (optional)](#local-embeddings-optional)
- [Troubleshooting](#troubleshooting)

## Using this template

1. Create the repo with the "Use this template" button on GitHub, or `gh repo create <owner>/<name> --template <owner>/python-mvp-starter --private --clone`.
2. Replace the template name: `name` in the root `pyproject.toml` and `package.json`, the `title` in `apps/api/src/api/http/app.py`, `<title>` in `apps/web/index.html`, the `<h1>` in `apps/web/src/app.tsx` and its test, the titles of this file and `CLAUDE.md`. Docker containers and volumes take the folder name: nothing to rename there.
3. Follow [Getting started](#getting-started), then run `/kickoff <subject>` in Claude Code.

## Getting started

Prerequisites: [uv](https://docs.astral.sh/uv/) 0.11+, Node 24.2+ with pnpm 10, Docker Desktop. uv installs Python 3.14 if needed.

```bash
uv sync                      # Python dependencies (.venv)
pnpm install                 # web app, e2e, git hooks
uv run poe env-init          # creates .env from .env.example; fill in ANTHROPIC_API_KEY if needed
uv run poe db-up             # PostgreSQL 18 + pgvector (app, app_test, app_e2e); starts Docker Desktop if needed
uv run poe db-migrate
uv run poe preflight         # everything should be green
uv run poe dev               # API http://127.0.0.1:3000, web http://127.0.0.1:5173 (Ctrl+C stops both)
```

On a fresh machine, also: set Docker Desktop to start at sign-in, `docker pull pgvector/pgvector:pg18`, `pnpm exec playwright install chromium`.

`uv run poe` lists every command; `CLAUDE.md` has the table.

## Structure

```
apps/api/                 Python API (uv workspace member, package `api`)
  src/api/domain/           records, value objects, pure rules (Result, Money, Category)
  src/api/application/      use cases + ports (Protocol), map_settled
  src/api/infrastructure/   SQLAlchemy tables, Alembic migrations, adapters, logger, clock
  src/api/http/             FastAPI app, middleware, problem+json, routes, wire schemas
  src/api/main.py           composition root
  tests/                    domain, application, http, infrastructure, integration, support
apps/web/                 React 19, Vite, TanStack Query, Tailwind v4, shadcn/ui
  src/api/generated/        zod schemas generated from the API (never edited by hand)
contracts/openapi.json    the API's OpenAPI document (generated, committed)
e2e/                      Playwright (API 3100, web 5174, app_e2e database)
scripts/                  check, coverage gate, contracts generator, preflight, dev, db… (stdlib)
tests/harness/            tests of the hooks and scripts
docs/adr/                 architecture decision records
.claude/                  the agent harness: settings, hooks, rules, skills, reviewer agent
```

## Adding a feature

By hand, following `category`:

1. Table in `infrastructure/db/tables.py`, then `uv run poe db-new create_<table>` (read the generated migration), `uv run poe db-migrate`.
2. Domain record and rules → use case + port → SQLAlchemy adapter → wire schemas + route → wiring in `http/app.py` and `main.py`.
3. `uv run poe contracts-gen`, then the web: a method in `ApiClient` (and its fake), TanStack Query hooks, a page in `src/features/<module>/`, its tab in `MODULES` (`src/app.tsx`).
4. `uv run poe check`, then a Conventional Commits commit.

With the agent:

- `/kickoff <subject>`: scope a new subject into `docs/brief.md`.
- `/slice <feature>`: all of the above for one entity and all of its operations, test first, one commit per layer (about 20 to 30 minutes).
- `/llm-feature <capability>`: a feature backed by the Claude API, behind a port, from verified templates.
- `/tdd <behavior>`: red, green, refactor for one behavior.
- `/prompt-creation <important|middle|low> <what>`: queue follow-up work as `prompts/XX_level_name.md`; run it later with `@prompts/<file>`.
- `/mvp-review [<branch> | <commit> | <from>..<to>]`: run by the developer; the read-only `mvp-reviewer` sub-agent reviews a frozen copy (a detached worktree outside the repo), then its findings are triaged (Blocking fixed, small Should fix fixed, the rest queued).

## Claude Code harness

The hooks in `.claude/hooks/` (declared in `.claude/settings.json`) run at fixed moments of a session, so the conventions don't depend on the agent remembering them. They are standard-library Python, run with `uv run --no-sync python` (about 170 ms), and tested in `tests/harness/`.

| When | Hook | What it does |
| --- | --- | --- |
| Session start | `session_start.py` | The preflight (Python, dependencies, `.env` keys, Docker, PostgreSQL, migrations of the three databases, schema drift, embeddings, ports) given to Claude before the first message. After a compaction or a resume: only what is not green, plus the branch and the last commits. Prunes week-old hook state. |
| Before each shell command | `pre_command.py` | Blocks the command and says what to do instead: pip/poetry/conda/`uv pip`/uvx/pipx, npm/yarn/npx/`pnpm dlx`, global installs, reading or writing `.env`, searches that walk the folder holding `.env`, `docker compose config --environment`, encoded PowerShell, forced recursive deletes, `git push`, destroying the PostgreSQL volume. Quoted text and heredocs written to a file are ignored; `bash -c`/`-lc` payloads, `$(…)` inside double quotes and heredocs fed to a shell are checked. |
| After each edit | `post_edit.py` | ruff (`check --fix` + `format`) on a Python file, Biome on a web file; remaining errors go back to Claude. Records the kind of change (Python, contracts, web). |
| Before handing back (Stop) | `stop_check.py` | Only if code changed (edits, or `git status` since the last green run): the checks those changes need, in parallel (`scripts/check.py`). While red, Claude keeps fixing; after 3 retries in a turn, it hands back saying the checks are still red. |

- `permissions.allow` lets the usual uv, pnpm, git and Docker commands run without a prompt; `permissions.deny` backs the command hook (`.env` reads and writes, pip, uvx, npx, `rm -rf`, `git push`).
- Path-scoped rules in `.claude/rules/` load with the files they cover: `python.md`, `python-tests.md`, `api.md`, `migrations.md`, `security/python-security.md`, and `web.md`, `typescript.md`, `typescript-tests.md`, `security/typescript-security.md` for the web app.
- MCP: Playwright (`.mcp.json`), limited to the local dev and e2e origins, to check the UI in a real browser.
- `AGENTS.md` points other coding agents at the same conventions.
- Git (husky): lint-staged (ruff, Biome) on commit, commitlint on the message, `uv run poe check` on push. CI (`.github/workflows/ci.yml`) runs the same check and e2e on every push and pull request.

## Tests and how they are enforced

| Kind | Where | How |
| --- | --- | --- |
| Domain, use cases | `apps/api/tests/{domain,application}/` | Pure functions, in-memory fakes of the ports, fixed clock and IDs |
| Port contracts | `apps/api/tests/support/contracts/` | One suite per repository port, run on the in-memory fake (unit) and on the SQLAlchemy adapter (integration): the fake can't drift |
| HTTP | `apps/api/tests/http/` | FastAPI `TestClient` on the app wired with fakes, no server; logs asserted with the real logger writing to memory |
| Integration | `apps/api/tests/integration/` | Adapters and the API on `app_test` (session time zone America/New_York); migrations checked against `tables.py` and rolled back and reapplied |
| Architecture | `apps/api/tests/architecture/` + import-linter | Layers, a pure domain, no skipped tests |
| Web | `apps/web/tests/` | Testing Library on happy-dom, with the `inMemoryApi` fake |
| Browser e2e | `e2e/*.spec.ts` | Playwright, API on 3100 and web on 5174, `app_e2e` database |
| Harness | `tests/harness/` | The hooks (including JSON piped to them, as Claude Code does) and every script |

What makes the checks fail (`uv run poe check`, all in parallel):

- **ruff** (lint and format, bandit rules included), **ty** (types), **import-linter** (architecture), **vulture + deptry** (dead code, unused or undeclared dependencies).
- **pytest + coverage, file by file** (`scripts/coverage_gate.py`): 80% of statements, branches and functions on `domain/`, `application/` and `http/schemas/`; at least 60% of statements and functions everywhere else. A file no test imports fails.
- **Contracts**: `contracts/openapi.json` and the generated zod must match the API's schemas.
- **Web**: tsc, Biome, Vitest with per-file coverage (60%), knip.
- No skipped or expected-to-fail test (an architecture test refuses them); Biome refuses `.only` and `.skip` in web tests, Playwright `forbidOnly`.

Where they run: before every push (husky), before Claude hands back after editing code (Stop hook, limited to what changed), and in CI. `uv run poe e2e` runs in CI and by hand.

## Observability

- Logs: structlog JSON lines on stdout; `uv run poe dev` shows them readably and appends them to `logs/api.ndjson`. Level from `LOG_LEVEL` (default `info`). One `request completed` line per request: method, path (no query string), status, duration.
- Every response has an `x-request-id` (ours: an incoming one is never trusted), repeated as `requestId` in problem+json bodies and shown in the UI as "Reference". Search the logs for its `request_id` to get the whole request, worker threads included.
- Business events: one `info` line each (`category created`), identifiers and closed values only. Tokens, cookies, keys and passwords are redacted; an exception keeps its type, first message line, SQLSTATE and frames (never the PostgreSQL DETAIL line that quotes the row).
- Browser errors the API didn't already answer go to `POST /api/client-errors` and are logged as `client error`.
- `GET /api/health` answers 503 only when the database is down; an optional dependency (Claude, embeddings) being down makes it `degraded`.
- Each Claude call logs a `claude call` line: model, outcome, duration, tokens, estimated cost. `uv run poe llm-usage` totals them per model.

Not included: metrics, tracing, alerting, hosted error tracking, a rate limit on `/api/client-errors`.

## Claude Code with an API key

To use a provided key instead of your claude.ai login, in one terminal only (PowerShell 7):

```powershell
$env:ANTHROPIC_API_KEY = Read-Host -MaskInput "Anthropic API key"   # hidden, not saved in history
claude
```

Accept the key when Claude Code offers it (or turn on "Use custom API key" in `/config`); `/status` shows it. Put the same key in `.env` yourself: the agent cannot read that file. Afterwards, close the terminal or `Remove-Item Env:ANTHROPIC_API_KEY`. Never paste the key into the conversation.

## Stack and why

| Piece | Why |
| --- | --- |
| uv workspace + pnpm workspace | One fast tool per language; locked, 24 h-old packages only, `uv audit` / `pnpm audit` |
| FastAPI + Pydantic (sync) | Typed routes, strict request schemas, an OpenAPI document for free; sync handlers keep the code and the tests simple and avoid asyncio's Windows pitfalls |
| SQLAlchemy Core + Alembic + psycopg 3 | Explicit typed SQL (no ORM magic); migrations autogenerated from `tables.py`, drift checked |
| Pydantic schemas → OpenAPI → generated zod | A renamed field breaks the web build; one source of truth, a small standard-library generator |
| Hexagonal + import-linter | Pure, testable domain; layer rules checked on every hand-back |
| structlog | JSON lines with the request ID from context variables, redaction as a processor |
| ruff, ty, vulture, deptry | Lint, format and type check in well under a second |
| React 19, Vite, TanStack Query, shadcn/ui | The TS starter's web app, unchanged in spirit |
| `CLAUDE.md`, rules, hooks, skills, reviewer | Conventions loaded per file; hooks that enforce them, tested; repeatable kickoff, slice, LLM feature and TDD; independent read-only review |

Decisions in detail: [docs/adr](docs/adr).

## Local embeddings (optional)

Semantic search ("office lease" finds "Rent for premises"). Without it, search falls back to full text and trigrams.

- `uv run poe embeddings-up` runs Ollama with `bge-m3` (1024 dimensions) on `127.0.0.1:11434` and downloads the model the first time (about 1.2 GB).
- Set `EMBEDDINGS_URL=http://127.0.0.1:11434` in `.env`; `/slice` § 4 adds the vector column, the port and the adapter from verified templates.
- `uv run poe embeddings-down` stops it; `uv run poe db-down` stops it too.

## Troubleshooting

- Docker Desktop stopped, or `500 Internal Server Error` just after it starts: `uv run poe db-up` waits up to 3 minutes for the engine. If it gives up, open Docker Desktop and check its status.
- Port 5432 held by another project's PostgreSQL: `uv run poe preflight` names the container; stop it, then `uv run poe db-up`.
- `app_test holds a migration this repo does not have`: another project's PostgreSQL answered on 5432 (see above).
- Port 3000 or 5173 in use: a dev server is still running: `uv run poe dev-stop`.
- `Stale: contracts/openapi.json`: an API schema or route changed: `uv run poe contracts-gen`.
- `bge-m3 not downloaded`: `uv run poe embeddings-up`.
