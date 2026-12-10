---
paths:
  - "**/tests/**/*.ts"
  - "**/tests/**/*.tsx"
  - "**/*.test.ts"
  - "**/*.test.tsx"
  - "e2e/**/*.ts"
---

# TypeScript tests (Vitest)

- Tests live in each package's `tests/` folder, with a tree that mirrors its `src/` (`apps/api/tests/domain/`, `apps/web/tests/features/`…). PostgreSQL integration: `*.int.test.ts` in `apps/api/tests/integration/`. Browser: `e2e/*.spec.ts` (Playwright).
- One `describe` per unit under test, one `it` per behavior: `it("returns an empty list when there are no categories")`.
- Arrange, Act, Assert structure, separated by a blank line. One behavior per test.
- `it.each` for variants of the same behavior.
- Import `describe`, `it` and `expect` from `vitest` explicitly, no globals.
- For ports: an in-memory fake that implements the port type, rather than `vi.mock`, checked by the port's contract suite (`apps/api/tests/support/contracts/`). Mocks are reserved for modules that cannot be replaced any other way.
- No network calls. The clock is injected as a parameter, or `vi.useFakeTimers()`; randomness is injected or seeded.
- Temporary files: `mkdtemp` in `os.tmpdir()`, removed in `afterEach`.
- Errors: `expect(() => f()).toThrow(MyError)` or `await expect(promise).rejects.toThrow(...)`.
- An async test always awaits its promises, otherwise it passes wrongly.
- No `.only` and no `.skip` (`describe`, `it`, `test`): Biome rejects them in `tests/` and `e2e/`. A test that cannot pass yet is not committed.
