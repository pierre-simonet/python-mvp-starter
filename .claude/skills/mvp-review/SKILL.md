---
name: mvp-review
description: Reviews committed code (Python API, React web app, e2e) with the read-only mvp-reviewer sub-agent, on a frozen copy of the target, then triages the findings (Blocking fixed now, a small Should fix fixed now, the rest queued with /prompt-creation). Use with /mvp-review (the current commit, HEAD), /mvp-review <branch> (the branch's commits since it left main), /mvp-review <commit>, or /mvp-review <from>..<to> (the commits after <from> up to <to>, as proposed at the end of /slice). The developer runs it, after a batch of slices or before a push.
argument-hint: "[<branch> | <commit> | <from>..<to>] (default: the current commit)"
disable-model-invocation: true
---

# MVP review: $ARGUMENTS

Review committed code with the `mvp-reviewer` sub-agent, then triage its findings. Only the developer starts this review: the agent never starts the reviewer on its own, between slices or before handing back. Uncommitted changes are not reviewed.

## 1. Resolve the target

Take the first row that matches `$ARGUMENTS`:

| Argument | Detected by | Tip | Changed files |
| --- | --- | --- | --- |
| none | | `HEAD` | `git show --name-only --format= --diff-filter=d --diff-merges=first-parent HEAD` |
| a range `<from>..<to>` | the argument holds `..`; `git rev-parse --verify --quiet "<end>^{commit}"` prints a hash for each end, and `git merge-base --is-ancestor <from> <to>` exits with 0 | `<to>` | `git diff --name-only --diff-filter=d <from> <to>` |
| a local branch | `git branch --list <arg>` prints a line | `<arg>` | `git diff --name-only --diff-filter=d main...<arg>` |
| a commit (hash, tag, `HEAD~2`) | `git rev-parse --verify --quiet "<arg>^{commit}"` prints a hash | `<arg>` | `git show --name-only --format= --diff-filter=d --diff-merges=first-parent <arg>` |
| anything else | | | Say the ref is unknown, then stop. |

- Keep the quotes around `<arg>^{commit}`: PowerShell reads `{}` as a script block.
- The three dots of `main...<arg>` start the diff at the merge-base, so commits merged from `main` are not reviewed again. `main` itself, or a branch with no commit of its own, gives an empty list.
- A range reviews the commits after `<from>`, up to `<to>` included: `/slice` proposes `/mvp-review <commit before the slice>..<last commit of the slice>`. `<to>` left out (`<from>..`) means `HEAD`. An end that is not a commit, or a `<from>` that is not an ancestor of `<to>`: say which, then stop. Three dots (`<from>...<to>`) are not supported: ask for two.
- `git show` also works on the first commit of the repo, which has no parent.
- A remote branch (`origin/x`) is read as a commit: create the local branch first to review all its commits.

## 2. Keep the code files

From the changed files, keep `apps/*/src/`, `apps/*/tests/` and `e2e/`. Drop `apps/web/src/api/generated/`, `contracts/` and `apps/web/src/components/ui/` (shadcn): they are generated or vendored. Docs, prompts, configs, the lockfiles, `scripts/` and `.claude/` are out of scope.

- Empty list: say "nothing to review in <target>: no application code changed", then stop.
- `git status --porcelain -- apps e2e` prints something: the review leaves those changes out. Say so in the hand-back.

## 3. Freeze a copy

The reviewer reads files on disk and cannot run git. The working tree may hold another version of these files (another branch, later commits, uncommitted work), or change during the review (another agent at work). So check out the tip in a detached worktree **outside the repo**:

```
git worktree add --detach <dir> <tip>
```

`<dir>` is a new folder `mvp-review-<short hash>` in Claude's scratchpad directory, or else in the system temp folder. Never inside the repo: ruff, pytest, Biome, Vitest and knip would scan it. No `uv sync` nor `pnpm install`: the reviewer only reads.

## 4. Review

- **One reviewer** for a commit, or for up to 30 files.
- **One reviewer per module** for more files across several modules. A module is the name in `domain/<module>/`, `features/<module>/` or `http/schemas/<module>.py`, singular or plural in route and test names. Each reviewer gets its module's files plus the files of no module (wiring such as `main.py`, `http/app.py`, `tables.py`, `app.tsx`, `query-keys.ts`, shared `columns.py`). Start them all in the same message so they run in parallel.

Each reviewer's prompt holds:

- "The repository root for this review is `<dir>`, at commit `<tip hash>`. Read every file there by absolute path, `CLAUDE.md` and `.claude/rules/` included. Never read the main checkout."
- The target, in one line: `commit <hash>: <subject>`, `range <from>..<to>: <n> commits` or `branch <name>: <n> commits since main`.
- The file list, relative to `<dir>`.

The developer asked for this review: wait for every report before going on. Then remove the copy with `git worktree remove <dir>`. If git refuses, say so and leave it: never force it.

## 5. Triage

Findings point at lines of the tip. Fix them here only if the tip is in the current branch: `git merge-base --is-ancestor <tip> HEAD` exits with 0. Then re-read each file before fixing: later commits may have moved the line, or fixed it already.

When reports overlap (several reviewers), merge the findings on the same file and problem first.

- **Blocking**: fix now, commit as `fix(<scope>): …`.
- **Should fix**: fix now only if it takes under 2 minutes and stays inside the reviewed files. Otherwise queue it with `/prompt-creation middle …`.
- **Suggestion**: queue it with `/prompt-creation low …`.
- Outside a timed session, the developer may ask to fix everything instead.

The tip is not in the current branch (a branch you are not on): fix nothing here. Queue every finding, Blocking as `important`, with the branch name and the tip hash in the prompt: the fixes belong on that branch.

## 6. Hand back

- The target, the number of files reviewed, and each reviewer's verdict.
- In one or two lines: what was fixed (commits) and what was queued (prompt files). The developer decides when the queue runs.
- The uncommitted changes left out of the review, if any.

Never `git push`.
