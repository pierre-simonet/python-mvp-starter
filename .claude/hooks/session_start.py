"""SessionStart hook: gives Claude the environment status before the first message.

- startup, clear: the full preflight (`uv run poe preflight`): Python, dependencies, .env,
  Docker, PostgreSQL, migrations, schema drift, ports.
- compact, resume: only what is not green, plus the branch and the last commits, so a slice
  under way can find its base commit again after the conversation was compacted.

Also records the files already changed when the session starts (`git status`), so the Stop hook
only checks what this session changes, and deletes the hook state of week-old sessions.
"""

import subprocess
import sys
from pathlib import Path
from typing import Final

from hooklib import (
    SessionState,
    emit_context,
    load_state,
    project_dir,
    prune_states,
    read_payload,
    save_state,
)
from stop_check import git_status_snapshot

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from preflight import Check, format_report, run_preflight

FULL_REPORT_SOURCES: Final = frozenset({"startup", "clear"})


def full_context(checks: list[Check]) -> str:
    red = sum(1 for check in checks if check.status == "fail")
    title = (
        f"Environment incomplete ({red} red item(s)): fix them before coding."
        if red
        else "Environment ready (uv run poe preflight):"
    )
    return f"{title}\n{format_report(checks)}"


def short_context(checks: list[Check], recent_commits: str, branch: str) -> str:
    not_green = [check for check in checks if check.status != "ok"]
    environment = format_report(not_green) if not_green else "Environment: all green."
    return (
        f"{environment}\n\nBranch {branch}, last commits (a slice's base commit is the parent "
        f"of its `feat(…): add <module> …` first commit):\n{recent_commits}"
    )


def remember_starting_point(root: Path, session: str) -> None:
    """Uncommitted work from before the session is not this session's change: snapshot it, unless
    the session already has state (a resume or a compaction keeps its pending changes)."""
    state = load_state(root, session)
    if state.dirty or state.snapshot:
        return
    save_state(root, session, SessionState(snapshot=git_status_snapshot(root)))


def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            check=True,
        ).stdout.strip()
    except OSError, subprocess.SubprocessError:
        return "(git unavailable)"


def main() -> int:
    payload = read_payload()
    root = project_dir(payload)
    prune_states(root)
    remember_starting_point(root, str(payload.get("session_id", "")))
    checks = run_preflight(root)
    if str(payload.get("source", "startup")) in FULL_REPORT_SOURCES:
        emit_context("SessionStart", full_context(checks))
    else:
        commits = _git(root, "log", "--oneline", "-12")
        branch = _git(root, "branch", "--show-current")
        emit_context("SessionStart", short_context(checks, commits, branch))
    return 0


if __name__ == "__main__":
    sys.exit(main())
