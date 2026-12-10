"""Who holds 127.0.0.1:5432? Every project created from this template publishes that port, so a
PostgreSQL from another project can answer instead of ours. Shared by preflight and db-up."""

import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

POSTGRES_HOST: Final = "127.0.0.1"
POSTGRES_PORT: Final = 5432
COMMAND_TIMEOUT: Final = 5.0
# A refused connection to 127.0.0.1 answers in milliseconds with Docker Desktop on Windows.
CONNECT_TIMEOUT: Final = 1.0


@dataclass(frozen=True, slots=True)
class PortOwner:
    kind: Literal["free", "own", "container", "process"]
    name: str = ""
    project: str = ""
    """Empty for a container started outside Compose (`docker run`)."""


def publisher_owner(output: str, own_container: str) -> PortOwner | None:
    """From `docker ps` lines `<name>\\t<compose project>`: None when no container publishes.

    Only running containers are listed, so ours listed means it bound 127.0.0.1:5432 itself.
    """
    publishers = [
        (parts[0], parts[1] if len(parts) > 1 else "")
        for parts in (line.split("\t") for line in output.splitlines())
        if parts[0]
    ]
    if any(name == own_container for name, _ in publishers):
        return PortOwner("own")
    if not publishers:
        return None
    name, project = publishers[0]
    return PortOwner("container", name=name, project=project)


def port_owner_hint(owner: PortOwner) -> str | None:
    """What keeps our database from starting: None when nothing does."""
    match owner.kind:
        case "free" | "own":
            return None
        case "container":
            project = f" (compose project {owner.project})" if owner.project else ""
            return (
                f"port {POSTGRES_PORT} held by {owner.name}{project}: "
                f"`docker stop {owner.name}`, then `uv run poe db-up`"
            )
        case "process":
            return (
                f"port {POSTGRES_PORT} held by a process outside Docker (a local PostgreSQL "
                "install?): stop it, then `uv run poe db-up`"
            )


def _docker(args: list[str], root: Path) -> str:
    return subprocess.run(
        ["docker", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=COMMAND_TIMEOUT,
        check=True,
    ).stdout


def port_answers(host: str = POSTGRES_HOST, port: int = POSTGRES_PORT) -> bool:
    """Connects rather than binds: a PostgreSQL on 0.0.0.0 can still let Windows bind
    127.0.0.1, while a connection reaches whatever the tests would reach."""
    try:
        with socket.create_connection((host, port), timeout=CONNECT_TIMEOUT):
            return True
    except OSError:
        return False


def find_postgres_port_owner(root: Path) -> PortOwner:
    """Needs a running Docker engine: raises when a docker command fails."""
    publishers = _docker(
        [
            "ps",
            "--filter",
            f"publish={POSTGRES_PORT}",
            "--format",
            '{{.Names}}\t{{.Label "com.docker.compose.project"}}',
        ],
        root,
    )
    own = _docker(["compose", "ps", "--all", "--format", "{{.Name}}", "db"], root).strip()
    container = publisher_owner(publishers, own)
    if container is not None:
        return container
    return PortOwner("process") if port_answers() else PortOwner("free")
