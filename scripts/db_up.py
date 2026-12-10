"""`uv run poe db-up`: starts Docker Desktop if needed, then PostgreSQL, and waits for its
healthcheck. A port 5432 held by another project's container, or by a process outside Docker,
is named instead of starting."""

import subprocess
import sys
from pathlib import Path
from typing import Final

from docker_engine import ensure_docker_engine, run_docker
from postgres_port import find_postgres_port_owner, port_owner_hint

ROOT: Final = Path(__file__).resolve().parents[1]


def main() -> int:
    if not ensure_docker_engine():
        return 1
    try:
        hint = port_owner_hint(find_postgres_port_owner(ROOT))
    except (OSError, subprocess.SubprocessError) as error:
        # Without the probe, Docker's own "port is already allocated" error still stops it.
        print(f"Could not check who holds port 5432 ({error}): starting anyway.", file=sys.stderr)
        hint = None
    if hint is not None:
        print(f"PostgreSQL not started: {hint}", file=sys.stderr)
        return 1
    return run_docker(["compose", "up", "-d", "--wait", "db"], ROOT)


if __name__ == "__main__":
    sys.exit(main())
