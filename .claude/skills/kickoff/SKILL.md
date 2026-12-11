---
name: kickoff
description: Frames a new subject before any code - in 5 minutes when the subject is already specified (entities, rules, screens or acceptance criteria given), in 10 minutes when it is open - by restating it, asking only the questions that change the model (with default answers), cutting the MVP around a demo scenario, splitting the work into /slice commands and writing docs/brief.md. Use with /kickoff <subject>, or when a new subject or product request arrives. It replaces any separate brainstorming, spec or planning step.
argument-hint: <subject text, or the path of a file that contains it>
---

# Kickoff: $ARGUMENTS

Frame this subject so the build can start quickly. Follow `CLAUDE.md`. Write no application code in this skill.

Default time budget for a short timed session (a 1h30 live exercise, for example): kickoff 5 or 10 min, **one slice per entity** (about 20 to 30 min with all of its operations), a Claude-backed capability 20 to 30 min, demo check 10 min. Plan few, whole slices: each extra slice pays its fixed cost again (framing, a pass through every layer with its commits, the final checks, e2e, the browser check and the summary: about 4 minutes). Whatever the demo scenario doesn't need is a stretch goal.

## Which path?

Read the subject first (if the argument is a file path, read the file), then pick one, and say which in one line:

- **Specified** (5 minutes): the subject already lists most of the entities or fields, the business rules, the screens, user stories or acceptance criteria. Follow **Fast path** below and skip sections 1 to 6.
- **Open** (10 minutes): a paragraph of intent, with the model and the scope still to invent. Skip **Fast path** and follow sections 0 to 7.

## Fast path (specified subject, 5 minutes)

The spec is the source of truth: don't restate it at length, don't re-cut a scope the author already chose.

1. **Environment**: as in section 0.
2. **Gaps only**: compare the spec with what the build needs (field types, money and dates, uniqueness, what happens on each error, what the UI shows) and list what is missing or contradictory. Ask at most 3 questions, each with a default answer, in one batch (AskUserQuestion when available). No gap: no question.
3. **Demo scenario**: take it from the spec's user stories or acceptance criteria, 3 to 5 steps.
4. **Slices**: map the spec onto `/slice` commands, most valuable first, **one per entity with every operation the spec gives it** (create, list, edit, delete, move…), as in section 5. A Claude-backed capability is its own slice (`/llm-feature`). What the demo scenario doesn't need becomes a stretch goal; say so rather than silently dropping it. Under each command, one **Model** line: the fields with their types, the rules and the error of each (see section 4). `/slice` then starts from it instead of framing again. The dataset, `category` and time-box rules of section 5 apply here too.
5. **Write and commit**: copy the subject unchanged into `docs/subject.md`, then a short `docs/brief.md` with only these sections: *Questions and answers*, *Demo scenario*, *Slices*, *Out of scope* (the stretch goals and anything set aside). Commit: `docs: add brief for <subject>`.
6. **Hand over**, as in section 7.

## 0. Environment

If the session-start preflight showed something red, fix it first (`uv run poe db-up` starts Docker Desktop and PostgreSQL; `uv run poe preflight` checks again).

## 1. Understand

- If the argument is a file path, read the file; otherwise the argument is the subject.
- Restate it in 2 or 3 sentences: who uses it, what problem it solves, what they get at the end.
- Glossary: the 3 to 8 business terms of the subject, one line each. They become the module, type and route names, in English (`transaction`, `forecast`…).

## 2. Ask

- At most 6 functional questions, only those whose answer changes the model or the scope. No technical questions: the stack is fixed.
- Give each question a default answer, so it can be accepted in one word.
- Ask them in one batch (the AskUserQuestion tool when available, 4 questions per call at most; otherwise a numbered list). Do not ask one question at a time.
- An unanswered question takes its default; note it as an assumption.

## 3. Cut the MVP

- **Demo scenario** first: 3 to 5 steps a user goes through at the end of the session ("I create… I see… I get…"). The scope is whatever this scenario needs, nothing more.
- **In**: the features the scenario needs.
- **Out** (written down, so it can be said out loud): authentication, roles, multi-tenancy, imports and exports, notifications, editing everything, pagination beyond a limit… unless the subject requires them.
- Defaults unless told otherwise: a single user, no login, EUR, dates in UTC.
- **Claude API**: plan it only if the subject's value depends on it (classify, extract, summarize, suggest). The app may use an `ANTHROPIC_API_KEY` set in `.env`. It then gets its own slice, behind a port, with an in-memory fake for tests.

## 4. Model

For each entity: fields and types (money → `Money` in integer minor units + currency, dates → `timestamptz`, closed sets → `Literal[...]`), relations (foreign keys), business rules and the error each one returns (409 conflict, 422 rule broken, 404 missing). Derived values (totals, balances, forecasts) are computed in the domain, not stored, unless the subject says otherwise.

If the subject has categories (income or expense), extend the existing `category` slice instead of recreating it.

## 5. Plan the slices

- An ordered list of `/slice` commands, the most valuable first; the first slice is the core of the demo scenario. Under each command, its **Model** line from section 4 (fields and types, rules → errors), so `/slice` doesn't frame it again.
- **One slice per entity, with all the operations the demo scenario needs** (create, list, edit, delete, move…): one pass through the layers, one set of final checks. Never split one entity's operations across slices to make them smaller: each extra slice repeats the framing, every layer's commit and the finish (about 4 minutes). Split only across entities, or when one entity alone would take more than about 30 minutes (many rules or screens); then cut along the demo scenario.
- Each slice can be demonstrated on its own. Mark as a stretch goal what the demo scenario doesn't need.
- When the subject ships a dataset, the first slice imports it and lists it (`/slice`, "Import a data file"); a Claude-backed step over many records follows `/llm-feature` § 3. When a dataset arrives later for an entity that already exists, its import route (and any column it needs, such as the records' original timestamps) goes into the next planned command, never into a slice of its own: a separate slice costs about 3.5 minutes of fixed overhead.
- The `category` reference slice stays until the planned slices are built. If the subject does not need it, plan its removal as the last step: `/slice` § 7 is the checklist (about 5 minutes). In a time-boxed session (an interview, a timed exercise), list it as "after the time box" under *Out of scope* (full path: the *Out* line of *MVP scope*), not as a numbered command: the demo doesn't need it.
- In a time-boxed session, take the smallest model that passes the demo scenario: no table, column or state the statement doesn't ask for (derived data such as a computed layout's zones is recomputed, not stored; a Claude-derived field is analysed or not, with no pending or failed lifecycle), and no retries, parallel calls or stale-answer handling unless the statement asks. Write the richer option down as out of scope.

## 6. Write and commit

Write `docs/brief.md` (update it if it exists), with these sections:

```markdown
# Brief: <subject name>

## Subject
<2-3 sentences>

## Glossary
- **term**: definition

## Questions and answers
- Question? → answer (or: **assumed** default)

## Demo scenario
1. …

## MVP scope
- In: …
- Out: …

## Model
- **Entity**: field (type), …; rules → errors

## Slices
1. `/slice <module>: <what it does>`
   - Model: field (type), …; rule → error
2. …
- Stretch: …

## Risks and open points
- …
```

Add an ADR in `docs/adr/` only for a real architecture decision taken now (for example, using the Claude API). Then commit: `docs: add brief for <subject>`. Never `git push`.

## 7. Hand over

In the chat, in under 10 lines: the restated subject, the demo scenario, the in/out scope, and the first command to run (`/slice …`). Then stop and wait for the go: the developer may want to discuss the plan before building.
