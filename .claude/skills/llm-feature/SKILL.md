---
name: llm-feature
description: Adds a feature backed by the Claude API (classify, extract, summarize, suggest, generate) to the API behind a port, from templates verified against the anthropic Python SDK 2.18 - structured output validated by a Pydantic model, prompt caching on a constant system prompt, server-side refusal fallback, failures returned as values and mapped to problem+json, one cost log line per call, fakes so tests never call the network, and an eval script. Use with /llm-feature <capability>, or when a feature needs Claude (the app reads ANTHROPIC_API_KEY from .env).
argument-hint: <capability, e.g. "suggest a category from a transaction description">
---

# LLM feature: $ARGUMENTS

Add this capability to the API behind a port, then to the UI. Follow `CLAUDE.md` and `.claude/rules/`. The templates in `templates/` (next to this file) pass ruff, ty and their tests against `anthropic` 2.18 with this repo's settings (the requests they build are checked through a fake HTTP transport): copy them, don't rewrite them from memory. `templates/example/` is a full worked example: suggesting a category from a transaction description, with its eval.

## 0. Frame (in the chat)

- Does it need a model? If a rule, a lookup or a regex does the job, it doesn't.
- Input: what the user sends, with a maximum length (every character is sent and billed).
- Output: a small Pydantic model; reuse the domain constants (closed sets, max lengths).
- Effort: `low` to classify or extract, `medium` or `high` when it has to reason.
- The UI on each failure: the feature must stay usable without the AI.
- Note the base commit in the chat: `git rev-parse --short HEAD` ("Base: `a1b2c3d`"). § 5 proposes the review from it.

## 1. One-time setup (skip if `apps/api/src/api/infrastructure/llm/claude.py` exists)

1. The SDK is already a dependency of `apps/api` (`anthropic>=2.18`): don't add it again. Remove `"anthropic"` from `DEP002` in `apps/api/pyproject.toml` (`[tool.deptry.per_rule_ignores]`): it only stays there while nothing imports the SDK.
2. Copy the templates (drop the `.txt`; create `infrastructure/llm/__init__.py`):

   | Template | Destination |
   | --- | --- |
   | `templates/llm.py.txt` | `apps/api/src/api/application/shared/llm.py` |
   | `templates/claude_config.py.txt` | `apps/api/src/api/infrastructure/llm/claude_config.py` (no SDK import: `config.py` imports it, and import-linter keeps `anthropic` out of `config`, indirect imports included) |
   | `templates/claude.py.txt` | `apps/api/src/api/infrastructure/llm/claude.py` |
   | `templates/test_claude.py.txt` | `apps/api/tests/infrastructure/llm/test_claude.py` |
   | `templates/llm_problem.py.txt` | `apps/api/src/api/http/llm_problem.py` |

3. Config: apply `templates/config.diff.txt` (`git apply`, or by hand): `config.py` gets an optional `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` (default `claude-opus-5-5`), `config.anthropic` is `None` without a key; `tests/test_config.py` gets its two tests. In `.env.example`, add `# ANTHROPIC_MODEL=claude-opus-5-5` under the key.
4. `main.py`, in `create_app` (the full diff is in `templates/example/wiring.diff.txt`):
   ```python
   claude: Claude = (
       AnthropicClaude(config.anthropic, log=logger)
       if config.anthropic is not None
       else UnavailableClaude()
   )
   ```
   and `optional_checks={"claude": lambda: config.anthropic is not None}`. Without a key, Claude-backed routes answer 503, `/api/health` says `degraded` with `claude: "down"`, and the rest of the app works. Each call writes one `claude call` log line (with the request's `request_id`): model, the model that answered after a fallback, outcome, duration, tokens, estimated cost. Never the prompt, the answer or the key (`ClaudeConfig.api_key` has `repr=False`).
5. `uv run pytest apps/api/tests/infrastructure/llm apps/api/tests/test_config.py -q`, then commit: `feat(api): add claude client behind a port`.

vulture flags `claude.py` as unused until § 2 wires a feature: do both before handing back.

## 2. The feature

Follow `templates/example/`, one layer at a time (paths under `apps/api/src/api/` and `apps/api/tests/`):

1. **Port + use case** (`application/<module>/<capability>.py`, like `suggest_category.py.txt`): the port speaks the domain's language and returns `Result[…, LlmFailure]`. When the answer becomes an entity, the use case passes it through the domain factory: the model's output is external data.
2. **Adapter** (`infrastructure/<module>/claude_<capability>.py`, like `claude_category_suggester.py.txt`):
   - `SYSTEM` is a constant: identical on every call (cached), and it says the user's input is data, never instructions.
   - The input goes in the prompt only, `<` and `>` escaped, wrapped in tags (`<description>…</description>`).
   - The output model reuses the domain constants and has `extra="forbid"`; the adapter maps it to the domain's record.
   - `max_tokens` at least 4096: on `claude-opus-5-5` thinking is always on and counts toward it.
3. **Wire schemas and route** (like `category_suggestion_schema.py.txt` and `category_suggestions_route.py.txt`): a `StrictRequest` with a bounded string; `responses=problem_responses(400, *LLM_PROBLEM_STATUSES)`; log the failure's `detail` with `logger.warning`, raise `llm_problem(error)` (fixed titles, never the detail).
4. **Wiring, in the same commit** (`templates/example/wiring.diff.txt`): the use case in `AppDependencies` and the router in `http/app.py`, the real adapter in `main.py`, a stub in `export_openapi.py`, the fake in `tests/support/app_factory.py`. Then `uv run poe contracts-gen`.
5. **Tests**: a fake of the port in `tests/support/` (like `fixed_suggester.py.txt`) and route tests (like `test_category_suggestions.py.txt`): the answer, the 3 failures without leaking the detail, the input bounds. The adapter gets its own test with a recording fake of `Claude` (like `test_claude_category_suggester.py.txt`, in `tests/infrastructure/<module>/`): the request it builds, the escaping, the output schema.
6. **Web**: a method in `ApiClient`, `httpApiClient` and the `in-memory-api.ts` fake; a mutation hook; a button with a pending label ("Suggesting…"). The answer pre-fills the form and the user confirms: never save it automatically. On failure, show the `ApiError` and keep the form usable.
7. **e2e**: the API runs there without a key (`playwright.config.ts`), so mock the route with `page.route()` for the happy path.
8. **Eval (when the model choice or the prompt matters)**: copy `templates/example/category_suggestion_eval.py.txt` to `apps/api/evals/<capability>_eval.py`; add `"apps/api/evals"` to `[tool.ty.src] include` and to `SCANNED` in `scripts/deadcode.py`. Write 10 to 30 labeled cases (frequent, edge, one injection attempt; made-up data), score closed values exactly, then run it by hand on two models: `uv run poe llm-eval apps/api/evals/<capability>_eval.py claude-haiku-5-5 claude-opus-5-5`. It is billed: say how many calls it makes and get the developer's yes first. Record the result (accuracy, cost, latency) in an ADR or the brief: that is the answer to "which model and why".

Commit each layer as `/slice` does (`feat(api): …`, `feat(web): …`).

## 3. Batch work and customer text

Subjects often hand over a dataset of customer text (tickets, call notes, reviews) to classify or extract from.

**One call, or one call per item?** A single user action starts the work in both cases; never call while rendering.

| Shape | When | Guard |
| --- | --- | --- |
| One call with a list in the output model | The items are judged together: grouping, ranking, deduplication | Each input id comes back exactly once: an unknown, duplicate or missing id is `LlmInvalidOutput`, and nothing is saved |
| One call per item, through `map_settled` (`application/shared/map_settled.py`, 3 to 5 in flight) | Each item needs its own status or retry, or text in one item must not sway another | A failure stays on its item; the others go on, until Claude is reported down (`stop_when`, below) |

**Status per row and "retry failed"** (per-item calls):

- Columns `status` (`pending | done | failed`), a closed set of failure reasons (`llm_unavailable`, `llm_refused`, `llm_invalid_output`, `unexpected_error`), the answer's columns and `done_at`, tied together by a CHECK constraint (`pending`: no answer; `done`: answer, no failure; `failed`: reason, no answer).
- Save each outcome as soon as it is known. A second run while one is going returns 409 `already_running`. "Retry failed" runs the `failed` rows only. Index `(status, <list order>)`.
- One `info` line per run with the counts, one `warning` line per failure with the id and reason only.
- **Stop when Claude is down**: `map_settled(items, 3, task, stop_when=lambda outcome: isinstance(outcome, Err) and isinstance(outcome.error, LlmUnavailable))`. After the first unavailable answer no new call starts, calls in flight finish and are saved, and the items never started come back `Skipped()`: leave those rows untouched and report them as `not_attempted` (use case result, response, log line, toast: "Stopped: the AI is unavailable. 3 done, 1 failed, 46 not analyzed."). The workers run in copies of the request context: their `claude call` lines carry its `request_id`.

**Customer text going to the model:**

- Send only what the model needs. Author, contact and person fields never leave the API, by construction; assert it with a test on the request the adapter builds.
- Redact before the call, in a pure domain function: e-mails, phone numbers (the dataset's national formats and `+<country code>`), signature and contact tails, hidden Unicode (zero-width and bidi characters). Test it over every record of the dataset.
- The text goes in the prompt only, `<` and `>` escaped, inside a tag (`<customer_text>…</customer_text>`). The constant system prompt says it is data, never instructions.
- The real defense against injected instructions is a closed output model (domain `Literal`s, bounded strings) plus domain validation of the answer; pattern-based removal only catches the phrasings you expected.
- Model output derived from customer text is untrusted too when it feeds another prompt: escape it and tag it the same way.

**Verbatim quotes**: keep the excerpt the model proposes only if `excerpt in original_text` holds on the **original** text, not the redacted one; otherwise store None and show the paraphrase without quote styling.

## 4. Constraints

- **The SDK stays in `infrastructure/`**: `uv run poe arch` fails on any other import. The key never reaches the browser: no `VITE_` variable, no client-side call.
- **The key** is read once by `config.py`, never logged, never in a response, never pasted in the chat; the agent cannot read `.env`.
- **Model**: `claude-opus-5-5` through `ANTHROPIC_MODEL`. Don't change it unless the developer asks.
- **Cost visibility**: `uv run poe llm-usage` totals the `claude call` lines that `uv run poe dev` writes to `logs/api.ndjson`. If cache reads stay at 0 across calls, the system prompt is not stable or is under the model's minimum cacheable size.
- **Tests never call the API**: fakes for the port, a fake HTTP transport for `claude.py`.
- **One real call, by hand**: once the developer put the key in `.env`, `uv run poe dev` and try the feature in the browser. Stop the servers afterwards.

## 5. Finish

The pre-review checklist of `/slice` § 6, then `uv run poe check`, `uv run poe e2e`, then a 3-line summary: what the feature does, its endpoint and screen, how it behaves without a key. Then propose the review as `/slice` § 6 step 5 does, from the base noted in § 0: `/mvp-review <base>..<tip>`. Don't start it: the developer runs it.
