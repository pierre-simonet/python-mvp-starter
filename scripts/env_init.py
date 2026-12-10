"""`uv run poe env-init`: creates .env as a copy of .env.example, never over an existing one.

The agent can run it: the command names no .env file, and the script prints no value. Filling in
secrets (ANTHROPIC_API_KEY) stays a developer step: the agent cannot open .env.
"""

import sys
from pathlib import Path
from typing import Final, Literal

ROOT: Final = Path(__file__).resolve().parents[1]

type EnvInitOutcome = Literal["created", "exists", "no_example"]

MESSAGES: Final[dict[EnvInitOutcome, str]] = {
    "created": "Created .env from .env.example. Fill in ANTHROPIC_API_KEY yourself if a feature "
    "needs it.",
    "exists": ".env already exists: left unchanged.",
    "no_example": ".env.example is missing: restore it from git first.",
}


def init_env(root: Path) -> EnvInitOutcome:
    try:
        content = (root / ".env.example").read_bytes()
    except FileNotFoundError:
        return "no_example"
    try:
        # "x": fails if .env exists, atomically, so a filled-in key is never lost.
        with (root / ".env").open("xb") as env_file:
            env_file.write(content)
    except FileExistsError:
        return "exists"
    return "created"


def main() -> int:
    outcome = init_env(ROOT)
    print(MESSAGES[outcome], file=sys.stderr)
    return 1 if outcome == "no_example" else 0


if __name__ == "__main__":
    sys.exit(main())
