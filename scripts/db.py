"""Migrations on the dev database, with DATABASE_URL loaded from .env:

uv run poe db-new <snake_case_name>   # autogenerate from tables.py: read and fix it!
uv run poe db-migrate                 # apply every pending migration
uv run poe db-rollback                # roll back the last one
uv run poe db-check                   # fail if tables.py and the migrations disagree
"""

import logging
import os
import re
import sys
from pathlib import Path
from typing import Final

from envfile import environment

ROOT: Final = Path(__file__).resolve().parents[1]
_NAME: Final = re.compile(r"[a-z][a-z0-9_]{2,60}")

COMMANDS: Final = {
    "migrate": ["upgrade", "head"],
    "rollback": ["downgrade", "-1"],
    "check": ["check"],
}


def alembic_arguments(argv: list[str]) -> list[str] | None:
    """The alembic command line for `db.py <action> [name]`, None when the input is invalid."""
    if not argv:
        return None
    action, rest = argv[0], argv[1:]
    if action == "new":
        if len(rest) != 1 or _NAME.fullmatch(rest[0]) is None:
            return None
        return ["revision", "--autogenerate", "-m", rest[0]]
    if action in COMMANDS and not rest:
        return COMMANDS[action]
    return None


class Steps(logging.Handler):
    """Prints Alembic's "Running upgrade/downgrade …" lines: with no alembic.ini, nobody would."""

    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if message.startswith("Running "):
            self.count += 1
            print(message)


def main(argv: list[str]) -> int:
    arguments = alembic_arguments(argv)
    if arguments is None:
        print(__doc__, file=sys.stderr)
        return 2
    os.environ.update(environment())
    from alembic.config import main as alembic  # noqa: PLC0415

    steps = Steps()
    migration_log = logging.getLogger("alembic.runtime.migration")
    migration_log.addHandler(steps)
    migration_log.setLevel(logging.INFO)
    alembic(argv=["--config", str(ROOT / "pyproject.toml"), *arguments])
    if argv[0] == "migrate" and steps.count == 0:
        print("Nothing to apply: the database is up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
