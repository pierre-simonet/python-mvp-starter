---
name: tdd
description: Builds one behavior with TDD (red, green, refactor) - pytest for the Python API, Vitest for the React web app - checking each step with the single test file, then the full checks once. Use with /tdd <behavior>, or when asked to add a behavior with TDD inside an existing module. For a whole new entity or screen, use /slice instead.
argument-hint: <behavior to implement>
---

# TDD: $ARGUMENTS

Run this cycle for the requested behavior. Follow `CLAUDE.md` and `.claude/rules/`.

## 1. Frame

- Restate the behavior in one sentence.
- Place it: API (`apps/api`) or web (`apps/web`), and the layer (domain, use case, adapter, route, page).
- List 2 to 4 cases: the nominal case, then the edge cases (empty, invalid, boundary, conflict).
- If the behavior is ambiguous, ask one question before writing code.

## 2. Red

Write the test for the first case where it mirrors `src/`:

| Layer | Test | Tools |
| --- | --- | --- |
| Domain rule | `apps/api/tests/domain/test_<module>.py` | records compared whole: `assert result == Err(InvalidX(...))` |
| Use case | `apps/api/tests/application/test_<use_case>.py` | the in-memory fake, `fixed_clock`, `sequential_ids()` |
| Repository behavior | the port's contract suite `apps/api/tests/support/contracts/<module>_repository_contract.py` | runs on the fake and on PostgreSQL |
| Route | `apps/api/tests/http/test_<modules>.py` | `client_for(build_test_app(...))`, responses parsed with the wire schemas |
| Page | `apps/web/tests/features/<module>/<modules>-page.test.tsx` | `renderWithApi` + `inMemoryApi`, `userEvent` |

Run only that file and check that it fails **for the expected reason** (assertion or missing name), not because of a typo:

- `uv run pytest apps/api/tests/domain/test_<module>.py -q`
- `pnpm --filter web exec vitest run tests/features/<module>/<modules>-page.test.tsx`

## 3. Green

The minimal code that makes this test pass, nothing more. Rerun the file until it is green.

## 4. Refactor

Names, duplication, immutability (frozen records, tuples), DDD boundaries. The file stays green.

## 5. Repeat

Back to step 2 for each remaining case, one at a time.

## 6. Verify and commit

- A rule's test must fail on a plausible wrong implementation: apply the mutant (`<` for `<=`, an off-by-one, a dropped rounding), run the file, see it fail, revert.
- `uv run poe check` (the Stop hook runs it too, limited to what changed).
- Commit in Conventional Commits (`feat(api): …`, `test(web): …`). No push.

## 7. Summarize in 3 lines

The delivered behavior and its cases; the files created or changed; what remains, or open questions.
