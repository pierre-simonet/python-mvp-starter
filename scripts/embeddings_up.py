"""`uv run poe embeddings-up`: starts the local embeddings service (Ollama, CPU) and downloads
the model once (about 1.2 GB, kept in a Docker volume). Optional: see /slice § Search."""

import sys
from pathlib import Path
from typing import Final

from docker_engine import ensure_docker_engine, run_docker

ROOT: Final = Path(__file__).resolve().parents[1]
EMBEDDINGS_MODEL: Final = "bge-m3"


def main() -> int:
    if not ensure_docker_engine():
        return 1
    started = run_docker(
        ["compose", "--profile", "embeddings", "up", "-d", "--wait", "ollama"], ROOT
    )
    if started != 0:
        return started
    return run_docker(["compose", "exec", "ollama", "ollama", "pull", EMBEDDINGS_MODEL], ROOT)


if __name__ == "__main__":
    sys.exit(main())
