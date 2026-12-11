"""PostToolUse hook (Edit, Write, MultiEdit): formats and fixes the edited file at once, sends
back what is still wrong, and records which kind of file changed for the Stop hook.

- Python: `ruff check --fix` then `ruff format` on that file only.
- Web (TS, JS, JSON, CSS): `biome format --write` on that file only, about 0.1 s. `biome check`
  costs about 0.6 s a file here: its type-aware nursery rules make it scan the whole project.
  The lint runs in the git pre-commit hook (lint-staged), the Stop hook and `uv run poe check`.

Unused imports and variables are left alone here: the import often comes one edit before its use.
The Stop hook, `uv run poe check` and the git pre-commit hook still refuse them.
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Final

from hooklib import (
    emit_block,
    head,
    load_state,
    project_dir,
    read_payload,
    save_state,
    tool_input_string,
    venv_bin,
)

PYTHON_SUFFIXES: Final = frozenset({".py", ".pyi"})
WEB_SUFFIXES: Final = frozenset({".ts", ".tsx", ".mts", ".js", ".mjs", ".cjs", ".json", ".css"})
WEB_ROOT_FILES: Final = frozenset(
    {
        "package.json",
        "pnpm-workspace.yaml",
        "biome.json",
        "knip.json",
        "playwright.config.ts",
        "tsconfig.json",
        "tsconfig.base.json",
    }
)
SKIPPED_PARTS: Final = frozenset({"node_modules", ".venv", "dist", "coverage", "__pycache__"})
UNUSED_RULES: Final = ("F401", "F841")
TOOL_TIMEOUT: Final = 50.0


def classify(relative: str) -> set[str]:
    """Kinds of change for the Stop hook: py, contracts (the API's OpenAPI may change), web."""
    path = relative.replace("\\", "/")
    name = path.rsplit("/", 1)[-1]
    if path.startswith(("apps/web/", "e2e/")) or path in WEB_ROOT_FILES:
        return {"web"}
    if path.startswith("contracts/"):
        return {"contracts"}
    if name.endswith((".py", ".pyi", ".toml", ".mako")):
        kinds = {"py"}
        if path.startswith("apps/api/src/"):
            kinds.add("contracts")
        return kinds
    return set()


def ruff_commands(ruff: Path, file: Path) -> list[list[str]]:
    ignored = ",".join(UNUSED_RULES)
    return [
        [str(ruff), "check", "--fix", "--ignore", ignored, "--output-format", "concise", str(file)],
        [str(ruff), "format", str(file)],
    ]


def biome_command(root: Path, file: Path) -> list[str] | None:
    package = root / "node_modules" / "@biomejs" / "biome" / "package.json"
    try:
        manifest = json.loads(package.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None
    bin_entry = manifest.get("bin")
    relative = bin_entry if isinstance(bin_entry, str) else (bin_entry or {}).get("biome")
    if not isinstance(relative, str):
        return None
    return [
        "node",
        str(package.parent / relative),
        "format",
        "--write",
        "--colors=off",
        "--no-errors-on-unmatched",
        str(file),
    ]


def _run(command: list[str], cwd: Path) -> tuple[int, str]:
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TOOL_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return 0, f"(skipped: {error})"
    return result.returncode, (result.stdout + result.stderr).strip()


def main() -> int:
    payload = read_payload()
    raw = tool_input_string(payload, "file_path")
    if raw is None:
        return 0
    root = project_dir(payload)
    file = Path(raw).resolve()
    try:
        relative = file.relative_to(root).as_posix()
    except ValueError:
        return 0  # outside the project
    if not file.exists() or SKIPPED_PARTS.intersection(file.parts):
        return 0
    kinds = classify(relative)
    if kinds:
        state = load_state(root, str(payload.get("session_id", "")))
        state.dirty = sorted(set(state.dirty) | kinds)
        save_state(root, str(payload.get("session_id", "")), state)

    if file.suffix in PYTHON_SUFFIXES:
        ruff = venv_bin(root, "ruff")
        if ruff is None:
            return 0
        code, output = 0, ""
        for command in ruff_commands(ruff, file):
            code, output = _run(command, root)
            if code != 0:
                break
        if code != 0:
            emit_block(f"ruff still reports errors in {relative}. Fix them now:\n{head(output)}")
    elif file.suffix in WEB_SUFFIXES and "web" in kinds:
        command = biome_command(root, file)
        if command is None:
            return 0
        code, output = _run(command, root)
        if code != 0:
            emit_block(f"Biome could not format {relative}. Fix it now:\n{head(output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
