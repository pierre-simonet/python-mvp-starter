"""Stop hook: before Claude hands back, the checks that the session's changes call for must be
green. Otherwise Claude keeps fixing (decision: block, with the failures), at most 3 times in a
row; then it hands back with a message saying the checks are still red.

Fast by design:
- nothing runs when the session changed no code (a question, a docs edit): uncommitted work from
  before the session is in the snapshot SessionStart took;
- only the toolchains the changes need: Python (ruff, ty, import-linter, dead code, pytest with
  the coverage gate), contracts (OpenAPI → zod freshness), web (tsc, Biome, Vitest, knip);
- they run in parallel (scripts/check.py).

What changed comes from the PostToolUse hook (edits) and from `git status` compared with the
last green run (files created by commands: a migration, generated contracts).
"""

import subprocess
import sys
from pathlib import Path
from typing import Final

from hooklib import (
    SessionState,
    emit,
    emit_block,
    load_state,
    project_dir,
    read_payload,
    save_state,
    venv_bin,
)
from post_edit import classify

MAX_BLOCKS: Final = 3
CHECK_TIMEOUT: Final = 270.0
SCOPE_OF_KIND: Final = {"py": "py", "contracts": "contracts", "web": "web"}


def git_status_snapshot(root: Path) -> dict[str, float]:
    """Changed and untracked files, with their modification times (deleted files: -1)."""
    try:
        output = subprocess.run(
            ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=True,
        ).stdout
    except OSError, subprocess.SubprocessError:
        return {}
    snapshot: dict[str, float] = {}
    entries = output.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in "RC":
            index += 1  # a rename is followed by its original path
        file = root / path
        snapshot[path] = file.stat().st_mtime if file.exists() else -1.0
    return snapshot


def changed_since(snapshot: dict[str, float], current: dict[str, float]) -> set[str]:
    changed = {path for path, mtime in current.items() if snapshot.get(path) != mtime}
    return changed | (set(snapshot) - set(current))


def kinds_of(paths: set[str]) -> set[str]:
    return set().union(*(classify(path) for path in paths)) if paths else set()


def scopes_for(kinds: set[str]) -> list[str]:
    return sorted({SCOPE_OF_KIND[kind] for kind in kinds if kind in SCOPE_OF_KIND})


def decide(state: SessionState, *, stop_hook_active: bool, kinds: set[str]) -> str:
    """What the hook does: `skip` (nothing changed), `release` (3 red retries), `check`."""
    if not kinds:
        return "skip"
    if stop_hook_active and state.blocks >= MAX_BLOCKS:
        return "release"
    return "check"


def run_checks(root: Path, scopes: list[str]) -> tuple[bool, str]:
    python = venv_bin(root, "python")
    if python is None:
        return False, "The project's virtual environment is missing: run `uv sync`."
    try:
        result = subprocess.run(
            [str(python), "scripts/check.py", "--scope", ",".join(scopes)],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=CHECK_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"The checks did not finish in {CHECK_TIMEOUT:.0f} s: run `uv run poe check`."
    return result.returncode == 0, (result.stdout + result.stderr).strip()


def main() -> int:
    payload = read_payload()
    root = project_dir(payload)
    session = str(payload.get("session_id", ""))
    state = load_state(root, session)
    active = payload.get("stop_hook_active") is True
    if not active:
        state.blocks = 0  # a new turn: up to 3 retries again
    current = git_status_snapshot(root)
    kinds = set(state.dirty) | kinds_of(changed_since(state.snapshot, current))
    match decide(state, stop_hook_active=active, kinds=kinds):
        case "skip":
            return 0
        case "release":
            state.blocks = 0
            save_state(root, session, state)
            emit(
                {
                    "systemMessage": "Checks still red after 3 retries: run `uv run poe check` "
                    "to see the details."
                }
            )
            return 0
    green, report = run_checks(root, scopes_for(kinds))
    if green:
        save_state(root, session, SessionState(dirty=[], blocks=0, snapshot=current))
        return 0
    state.dirty = sorted(kinds)
    state.blocks += 1
    save_state(root, session, state)
    emit_block(
        f"Checks are red (retry {state.blocks}/{MAX_BLOCKS}). Fix them before handing back:\n\n"
        + report
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
