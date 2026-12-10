# 0005 — A harness that enforces the rules on the agent

- Status: accepted
- Date: 2026-12-10

## Context

The code is written with an agent (Claude Code). Instructions alone are followed most of the time, not always. Quality must hold even when we delegate, and a feature must not take long to land.

## Decision

- Short instructions: `CLAUDE.md` (and `AGENTS.md` for other agents), rules per file type in `.claude/rules/`.
- Hooks that **enforce** them, in standard-library Python (`uv run --no-sync python`, about 170 ms; `dataclasses` is kept out of the command hook's imports for that):
  - at startup: the preflight; after a compaction, only what is not green plus the last commits;
  - before a command: package managers other than uv/pnpm, tools fetched on the fly, `.env` reads and writes, root-walking searches, forced recursive deletes, `git push`, volume destruction, encoded PowerShell. Heredocs written to a file are text; `bash -c`/`-lc`, `$(…)` in double quotes and heredocs fed to a shell are checked;
  - after an edit: ruff or Biome on that file;
  - before handing back: only the toolchains the changed files need (Python, contracts, web), **in parallel**; changes come from the edit hook and from `git status` against the last green run, so files created by commands count. `stop_hook_active` resets the 3-retry budget per turn.
- Every hook and script is importable and tested (`tests/harness/`), the hooks also by piping JSON to them.
- Review by a read-only sub-agent (`mvp-reviewer`) on a frozen worktree, run by the developer with `/mvp-review`.
- The way of working as skills: `/kickoff`, `/slice`, `/tdd`, `/llm-feature`, `/prompt-creation`.
- Conventional Commits checked by commitlint; pushing stays human; CI runs the full check and e2e.

## Consequences

- Every agent turn that changed code ends on a green repo, or on a red that is explicitly reported.
- The checks a turn needs take seconds (Python only: about 10 s; Python and web: about 25 s on the starter).
- The hooks are guardrails for habits, not a security boundary: `permissions.deny` backs them up.
