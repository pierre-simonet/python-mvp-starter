"""Shared by the Claude Code hooks (.claude/settings.json). Standard library only: the hooks
must run before `uv sync`, in a fresh clone.

Hooks answer Claude Code through stdout JSON (`decision: block` + `reason`, or
`additionalContext`) or, for PreToolUse, stderr + exit code 2. State that must survive between
hook calls of one session (files changed, retry count) lives in .claude/state/<session>.json.
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Final

STATE_DIR_NAME: Final = ".claude/state"
STATE_MAX_AGE_SECONDS: Final = 7 * 24 * 3600
REASON_LIMIT: Final = 4000
SECTION_LIMIT: Final = 1500


def read_payload(raw: str | None = None) -> dict[str, Any]:
    text = sys.stdin.read() if raw is None else raw
    try:
        payload = json.loads(text or "{}")
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def tool_input_string(payload: dict[str, Any], key: str) -> str | None:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    value = tool_input.get(key)
    return value if isinstance(value, str) else None


def project_dir(payload: dict[str, Any]) -> Path:
    raw = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or "."
    return Path(str(raw)).resolve()


def venv_bin(root: Path, tool: str) -> Path | None:
    """A console script of the project's .venv (`ruff`, `python`…), None when not installed."""
    for folder, suffix in (("Scripts", ".exe"), ("bin", "")):
        candidate = root / ".venv" / folder / f"{tool}{suffix}"
        if candidate.exists():
            return candidate
    return None


class SessionState:
    """What the hooks of one session share. A plain class: `dataclasses` imports `inspect`,
    about 50 ms, and the command hook runs before every shell command."""

    def __init__(
        self,
        dirty: list[str] | None = None,
        blocks: int = 0,
        snapshot: dict[str, float] | None = None,
    ) -> None:
        self.dirty = dirty or []
        """Kinds of files changed since the last green check: py, contracts, web."""
        self.blocks = blocks
        """Stop hook blocks in a row while the checks stay red."""
        self.snapshot = snapshot or {}
        """`git status` paths and their modification times at the last green check."""

    def to_json(self) -> str:
        return json.dumps({"dirty": self.dirty, "blocks": self.blocks, "snapshot": self.snapshot})


def _state_path(root: Path, session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", session_id or "unknown")
    return root / STATE_DIR_NAME / f"{safe}.json"


def load_state(root: Path, session_id: str) -> SessionState:
    try:
        data = json.loads(_state_path(root, session_id).read_text(encoding="utf-8"))
        return SessionState(
            dirty=[str(kind) for kind in data.get("dirty", [])],
            blocks=int(data.get("blocks", 0)),
            snapshot={str(k): float(v) for k, v in data.get("snapshot", {}).items()},
        )
    except OSError, ValueError, TypeError, AttributeError:
        return SessionState()


def save_state(root: Path, session_id: str, state: SessionState) -> None:
    path = _state_path(root, session_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(state.to_json(), encoding="utf-8")


def prune_states(root: Path, now: float | None = None) -> int:
    """Deletes the state files of sessions older than a week. Returns how many it deleted."""
    folder = root / STATE_DIR_NAME
    if not folder.is_dir():
        return 0
    limit = (now if now is not None else time.time()) - STATE_MAX_AGE_SECONDS
    deleted = 0
    for path in folder.glob("*.json"):
        try:
            if path.stat().st_mtime < limit:
                path.unlink()
                deleted += 1
        except OSError:
            continue
    return deleted


def head(text: str, limit: int = SECTION_LIMIT) -> str:
    return text if len(text) <= limit else text[:limit] + "\n[…truncated]"


def tail(text: str, limit: int = SECTION_LIMIT) -> str:
    return text if len(text) <= limit else "[…truncated]\n" + text[-limit:]


def emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")


def emit_block(reason: str) -> None:
    emit({"decision": "block", "reason": head(reason, REASON_LIMIT)})


def emit_context(event: str, text: str) -> None:
    emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}})
