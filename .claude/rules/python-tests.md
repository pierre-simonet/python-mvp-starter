---
paths:
  - "**/tests/**/*.py"
---

# Python tests (pytest)

- Tests mirror `src/`: `apps/api/tests/domain/`, `application/`, `http/`, `infrastructure/`. PostgreSQL tests live in `apps/api/tests/integration/` (marked `integration` automatically: `uv run poe test-unit` skips them). Harness tests (hooks, scripts) in `tests/harness/`.
- One test function per behavior, named as a sentence: `test_rejects_a_name_already_taken_ignoring_case`. A class groups the tests of one unit when there are several.
- Arrange, Act, Assert, separated by a blank line. `@pytest.mark.parametrize` for variants of one behavior.
- Fakes, not mocks: an in-memory class that satisfies the port, checked by the port's contract suite (`tests/support/contracts/`). `monkeypatch` / `unittest.mock` only for what cannot be injected.
- Deterministic: `FIXED_NOW`, `fixed_clock`, `sequential_ids()` and `uuid_n(n)` from `tests/support/fixtures.py`; no network; randomness injected.
- Records compared whole (`assert result == Ok(Category(...))`): frozen dataclasses compare by value.
- HTTP: `client_for(build_test_app(...))` (in-process `TestClient`, fakes, no server). A test-only route (`app.add_api_route`) checks generic behavior without a business module. Responses are parsed with the wire schemas (`ProblemDto.model_validate(...)`).
- Logs: `memory_logger()` passed to `build_test_app(logger=...)`, then assert on the JSON lines.
- Temporary files: the `tmp_path` fixture.
- Errors: `with pytest.raises(MyError, match="..."):`.
- No `pytest.skip`, `skipif`, `xfail` or `importorskip`: an architecture test refuses them. A test that cannot pass yet is not committed.
- Run one file while working: `uv run pytest apps/api/tests/domain/test_category.py`. The full suite and the coverage gate run at hand-back.
