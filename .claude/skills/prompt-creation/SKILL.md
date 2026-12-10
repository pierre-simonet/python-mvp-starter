---
name: prompt-creation
description: Saves a self-contained prompt for later in ./prompts as XX_level_name.md (XX the next id, level important, middle or low, name in kebab-case), so follow-up work is queued without cutting the current flow. Use with /prompt-creation <level> <what to do later>, or on your own when you find work outside the current task (a bug, a review point, a refactor, the next slice) - write it, say so in one line, then resume. It replaces any separate brainstorming or planning step.
argument-hint: <important|middle|low> <what to do later>
---

# Prompt creation: $ARGUMENTS

Write one prompt file that a fresh session can run later, then go back to what you were doing. The prompt is a queue entry: **don't start the work, don't commit**.

## 1. Level

| Level | Means |
| --- | --- |
| `important` | Blocks the demo scenario or a must-have of the subject, or is a bug in behavior already shipped |
| `middle` | Should be done: hardening, a review point, cost, a missing test |
| `low` | Nice to have: polish, a stretch goal |

If the arguments don't name a level, pick one and say which in the reply.

## 2. File name

- **Id**: list `prompts/` (create it if missing). Take the largest leading number among names that start with digits followed by `-` or `_` (both `01-old-name.md` and `06_middle_name.md` count), add one, and pad it to 2 digits: `07`. The first prompt is `01`.
- **Name**: a kebab-case slug of 2 to 6 words that names the work, not the problem: `category-filter`, `cache-system-prompt`.
- Result: `prompts/<id>_<level>_<name>.md`, for example `prompts/07_important_category-filter.md`.

## 3. Content

It runs later, after a `/clear` or in another session: it must stand on its own. Follow this shape and drop the sections that don't apply:

```markdown
<First line: the command that runs it, such as `/tdd …`, `/slice …` or `/llm-feature …`, or a one-sentence task.>

## Context

Why this is needed, with evidence: file paths (`path:line`), commit hashes, measured numbers, the command that shows the problem. What is already done.

## Decisions already taken (don't ask again)

## What to do

## Tests

## Verify

The real check, and stopping every server it starts.

## Out of scope

Commit as `type(scope): …`. Never `git push`.
```

- English only, whatever the language of the conversation.
- Never write secrets, `.env` values, or personal data from the dataset (names, e-mails, phone numbers): describe them ("the e-mail in record 12").
- If it depends on another prompt, cite it by file name: "run `03_middle_retry-failed-suggestions.md` right after this one".
- Write the decisions the developer already made, so the next session doesn't ask again. List the real open questions as "stop and ask the developer if …".

## 4. Facts

- **Run by the developer** (`/prompt-creation …`): check each claim by reading the files or running a read-only command before writing it.
- **Mid-task, on your own**: don't break the flow. Use what you already know plus, at most, a couple of quick reads, and put anything unverified under a `## Verify first` section at the top.

## 5. Hand back

- Reply in one line: `Queued prompts/07_important_category-filter.md: <one-line summary>.`
- Then resume the current task where it was. Mid-task, no permission question is needed: the file only adds an entry to the queue, and the developer decides when to run it.
- Don't commit the file and don't edit other prompts, unless the developer asks.
