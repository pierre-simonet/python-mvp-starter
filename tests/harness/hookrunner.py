"""Runs the hooks the way Claude Code does: JSON on stdin, the project dir in the environment."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Final

REPO: Final = Path(__file__).resolve().parents[2]
HOOKS: Final = REPO / ".claude" / "hooks"


def run_hook(name: str, payload: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOKS / name)],
        input=payload,
        capture_output=True,
        text=True,
        cwd=cwd,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)},
        timeout=60,
        check=False,
    )
