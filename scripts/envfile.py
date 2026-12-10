"""Reads the repo's .env without printing or returning more than the scripts ask for.

The scripts load it themselves (`uv run poe dev`, `db-migrate`…), so no tool needs a plugin and
the agent never needs to read the file: its values only ever reach a child process.
"""

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final

ENV_FILE: Final = Path(__file__).resolve().parents[1] / ".env"
_LINE: Final = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def parse_env(text: str) -> dict[str, str]:
    """KEY=value lines; `#` comments and blank lines ignored; one level of quotes removed."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _LINE.match(line)
        if match is None:
            continue
        key, value = match.groups()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def environment(path: Path = ENV_FILE, base: Mapping[str, str] | None = None) -> dict[str, str]:
    """`base` (the process environment by default) completed by the .env values it lacks:
    a variable already set wins, as with every dotenv loader."""
    current = dict(os.environ if base is None else base)
    if path.exists():
        for key, value in parse_env(path.read_text(encoding="utf-8")).items():
            current.setdefault(key, value)
    return current
