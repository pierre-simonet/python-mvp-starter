---
paths:
  - "**/*.py"
---

# Python

## Typing (ty runs on every hand-back)

- Every function annotated, parameters and return. No `Any` (`object` plus a check, or a precise type); `cast` only with a comment saying why it holds.
- No `# type: ignore` / `# ty: ignore` without the reason on the same line.
- Closed sets: `Literal[...]`. A `match` on a union ends with `case unreachable: assert_never(unreachable)`: ty fails when a case is missing.
- Identifiers: `NewType` (`CategoryId = NewType("CategoryId", UUID)`). Aliases: `type X = ...` (PEP 695).
- Ports and structural types: `Protocol`, never an ABC.

## Immutability first (records)

- A record is `@dataclass(frozen=True, slots=True, kw_only=True)`; a change makes a copy (`dataclasses.replace`). Mutable classes only for in-memory fakes and caches.
- Collections that cross a boundary are `tuple`, `frozenset` or `Mapping`: never return a list someone else could mutate. Constants are `Final`.
- Never mutate an argument.

## Errors

- A business error is a value: `Result` = `Ok(value)` / `Err(error)` (`api.domain.shared.result`), the error a frozen dataclass per kind.
- An exception is for the unexpected only: a specific class, raised `from` its cause. No bare `except:`, no `except Exception: pass`.

## Code

- `datetime` always timezone-aware (`datetime.now(UTC)`; ruff's DTZ rules refuse the rest). Money never as `float` (`Money`, integer minor units).
- No `print` outside `scripts/`: the logger (`structlog`) in the app.
- Short functions, early returns. Comments say why, never what.
- English names: `snake_case` for functions and variables, `PascalCase` for classes, `UPPER_CASE` for constants.
- No class where a function and a record are enough; no inheritance for reuse.
