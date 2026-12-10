# 0007 — Python quality gates: ruff, ty, import-linter, vulture, deptry, a per-file coverage gate

- Status: accepted
- Date: 2026-12-10

## Context

The TS starter's gates were tsc, Biome, Vitest with per-file coverage thresholds, dependency-cruiser and knip. The Python side needs the same guarantees, and fast, because they run on every hand-back.

## Decision

- **ruff** for lint and format (bandit, naive datetimes, pytest style, annotations…), LF line endings.
- **ty** for types (checked on the starter: exhaustive `match` with `assert_never`, Protocol conformance, frozen dataclasses, `NewType`), about 0.4 s on the repo.
- **import-linter** for the layers and forbidden imports (frameworks and I/O modules out of the domain, the Anthropic SDK in infrastructure only), plus an AST test that the domain imports only allowlisted standard modules.
- **vulture**, filtered to unused functions, classes, methods and imports (its field findings are noise on dataclasses and Pydantic models), and **deptry** for dependencies, in `scripts/deadcode.py`.
- **Coverage per file** (`scripts/coverage_gate.py` over coverage.py's JSON): coverage.py only knows a global threshold. 80% of statements, branches and functions on domain, application and wire schemas; 60% of statements and functions elsewhere. A file no test imports shows 0% and fails, which replaces dependency-cruiser's "reached by tests" rule.
- pytest without xdist: the starter's suite runs in a few seconds; worker startup would cost more than it saves. Reconsider when the suite passes a minute.

## Consequences

- `uv run poe check` runs every gate in parallel (`scripts/check.py`); the Stop hook runs the subset the changes need.
