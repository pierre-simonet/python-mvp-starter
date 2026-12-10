# Agent instructions

This repository's conventions are written for every coding agent (Claude Code, Codex, Cursor, Copilot…) in **[CLAUDE.md](CLAUDE.md)**: read it first, then the rule files in `.claude/rules/` that match the files you touch (their `paths:` front matter says which).

The essentials, if you read nothing else:

- Python with **uv only**, web with **pnpm only**. Commands: `uv run poe` lists them; `uv run poe check` runs every check.
- DDD + hexagonal API in `apps/api/src/api` (domain → application → infrastructure → http); immutable records (frozen dataclasses), business errors as `Result` values.
- Test first; one commit per step in Conventional Commits; never `git push`.
- Never read or write `.env`; never log personal data, prompts or secrets.
- After changing an API schema or route: `uv run poe contracts-gen`.

The workflows (`/kickoff`, `/slice`, `/tdd`, `/llm-feature`, `/prompt-creation`, `/mvp-review`) are in `.claude/skills/*/SKILL.md`: an agent without skill support can follow those files as plain instructions.
