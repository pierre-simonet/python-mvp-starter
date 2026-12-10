---
paths:
  - "apps/web/tests/**/*.ts"
  - "apps/web/tests/**/*.tsx"
  - "e2e/**/*.ts"
---

# TypeScript tests (Vitest, Playwright)

- Web tests live in `apps/web/tests/`, with a tree that mirrors `src/`. Browser tests: `e2e/*.spec.ts` (Playwright, API on 3100 and web on 5174, `app_e2e` database).
- One `describe` per unit under test, one `it` per behavior: `it("returns an empty list when there are no categories")`.
- Arrange, Act, Assert, separated by a blank line. One behavior per test. `it.each` for variants of the same behavior.
- Import `describe`, `it` and `expect` from `vitest` explicitly, no globals.
- The API is the in-memory fake `inMemoryApi` (`tests/support/in-memory-api.ts`) through `renderWithApi`: never `vi.mock` of fetch. It reproduces the API's rules (a 409 or 422 as an `ApiError`).
- Responses and request bodies come from the generated contracts (`src/api/generated/contracts.ts`): a test that builds one parses it with the schema.
- No network calls. Clock injected or `vi.useFakeTimers()`; randomness injected or seeded. Tests run with `TZ=America/New_York`.
- An async test always awaits its promises, otherwise it passes wrongly.
- e2e: each spec opens its own tab first; what depends on Claude or embeddings is mocked with `page.route()`; names are unique (`E2E ${Date.now()}`) since the database is not emptied.
- No `.only` and no `.skip`: Biome rejects them in `tests/` and `e2e/`, Playwright has `forbidOnly`. A test that cannot pass yet is not committed.
