"""Starts Docker Desktop when its engine is down and waits until the engine really serves
requests (right after starting, it answers HTTP 500 for a while). Shared by db-up and
embeddings-up."""

import subprocess
import sys
import time
from pathlib import Path
from typing import Final

ENGINE_TIMEOUT: Final = 180.0
POLL_INTERVAL: Final = 3.0
PROBE_TIMEOUT: Final = 15.0


def docker_succeeds(args: list[str]) -> bool:
    try:
        subprocess.run(["docker", *args], capture_output=True, timeout=PROBE_TIMEOUT, check=True)
    except OSError, subprocess.SubprocessError:
        return False
    return True


def engine_ready() -> bool:
    """The image API is the one that answers 500 while the engine warms up."""
    return docker_succeeds(["image", "ls", "--quiet"])


def ensure_docker_engine() -> bool:
    """Starts Docker Desktop if needed and waits for its engine. False if it never got ready."""
    if engine_ready():
        return True
    print("Docker engine is not ready: starting Docker Desktop…", file=sys.stderr)
    # Already starting, or an old Desktop without this command: the wait below decides.
    docker_succeeds(["desktop", "start", "--detach"])
    deadline = time.monotonic() + ENGINE_TIMEOUT
    while time.monotonic() < deadline:
        if engine_ready():
            return True
        time.sleep(POLL_INTERVAL)
    print(
        f"Docker engine still not ready after {ENGINE_TIMEOUT:.0f} s: "
        "open Docker Desktop and check its status.",
        file=sys.stderr,
    )
    return False


def run_docker(args: list[str], cwd: Path) -> int:
    """Runs a docker command with its output shown; returns its exit code."""
    try:
        return subprocess.run(["docker", *args], cwd=cwd, check=False).returncode
    except OSError as error:
        print(f"docker could not run: {error}", file=sys.stderr)
        return 1
