"""`uv run poe preflight`: is the environment ready to build? Python, dependencies, .env, Docker,
PostgreSQL, migrations, schema drift, ports. .env values are never printed, only key names.

The SessionStart hook reuses `run_preflight` to give Claude the environment status before the
first message. Standard library only: it must work before `uv sync`.
"""

import re
import socket
import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from dev_stop import DEV_SERVER_PORTS
from envfile import environment, parse_env
from postgres_port import PortOwner, find_postgres_port_owner, port_owner_hint

ROOT: Final = Path(__file__).resolve().parents[1]
MIGRATIONS: Final = ROOT / "apps/api/src/api/infrastructure/db/migrations/versions"
REQUIRED_ENV_KEYS: Final = ("DATABASE_URL", "DATABASE_URL_TEST", "DATABASE_URL_E2E", "PORT")
OPTIONAL_ENV_KEYS: Final = ("ANTHROPIC_API_KEY",)
MIN_PYTHON: Final = (3, 14)
COMMAND_TIMEOUT: Final = 5.0
# `alembic check` connects and compares the whole schema; SessionStart allows 30 s in total.
DRIFT_TIMEOUT: Final = 20.0
EMBEDDINGS_MODEL: Final = "bge-m3"

type Status = Literal["ok", "warn", "fail"]
ICONS: Final[dict[Status, str]] = {"ok": "✔", "warn": "⚠", "fail": "✖"}


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    status: Status
    detail: str


def check_python(version: tuple[int, int, int]) -> Check:
    text = ".".join(map(str, version))
    if version[:2] >= MIN_PYTHON:
        return Check("Python", "ok", text)
    required = ".".join(map(str, MIN_PYTHON))
    return Check("Python", "fail", f"{text}: Python {required} or later is required")


def check_env_content(content: str | None) -> Check:
    """Status of the expected keys, from the .env content (never returned)."""
    if content is None:
        return Check(".env", "fail", "missing: run `uv run poe env-init`")
    env = parse_env(content)
    missing = [key for key in REQUIRED_ENV_KEYS if not env.get(key)]
    if missing:
        return Check(".env", "fail", f"missing or empty keys: {', '.join(missing)}")
    empty = [key for key in OPTIONAL_ENV_KEYS if not env.get(key)]
    if empty:
        return Check(".env", "warn", f"to fill in when needed: {', '.join(empty)}")
    return Check(".env", "ok", "all keys are set")


_REVISION: Final = re.compile(r'^revision: str = "([^"]+)"', re.MULTILINE)
_DOWN: Final = re.compile(r'^down_revision: [^=]+= "([^"]+)"', re.MULTILINE)


def head_revisions(sources: Sequence[str]) -> set[str]:
    """The revisions no other migration builds on, read from the migration files' text."""
    revisions = {match.group(1) for source in sources if (match := _REVISION.search(source))}
    parents = {match.group(1) for source in sources if (match := _DOWN.search(source))}
    return revisions - parents


def migrations_check(database: str, applied: str | None, heads: set[str]) -> Check:
    name = f"Migrations {database}"
    if applied is not None and applied in heads:
        return Check(name, "ok", "up to date")
    if database == "app":
        return Check(name, "fail", "pending: run `uv run poe db-migrate`")
    return Check(name, "warn", "pending: applied by the next test run")


def stopped_database_check(owner: PortOwner | None) -> Check:
    """Our db container is not healthy: name whatever holds its port, or ask to start it."""
    if owner is None:
        return Check("PostgreSQL", "fail", "db container stopped: run `uv run poe db-up`")
    if owner.kind == "own":
        return Check(
            "PostgreSQL",
            "fail",
            "db container running but not healthy: `uv run poe db-up` waits for it, "
            "`uv run poe db-logs` shows why",
        )
    hint = port_owner_hint(owner) or "db container stopped: run `uv run poe db-up`"
    return Check("PostgreSQL", "fail", hint)


def drift_check(returncode: int | None, output: str) -> Check:
    """`alembic check`: tables.py against the migrated dev database."""
    if returncode == 0:
        return Check("Schema", "ok", "tables.py matches the migrations")
    if returncode is None:
        return Check("Schema", "warn", "not verified in time: run `uv run poe db-check`")
    if "New upgrade operations detected" in output:
        return Check(
            "Schema",
            "fail",
            "tables.py differs from the migrations: run `uv run poe db-new <name>`",
        )
    return Check("Schema", "warn", "could not compare: run `uv run poe db-check` for details")


def embeddings_check(health: str, models: str) -> Check:
    """Optional: off is fine, running without its model is not."""
    if health != "healthy":
        return Check("Embeddings", "ok", "off (optional: `uv run poe embeddings-up`)")
    if EMBEDDINGS_MODEL in models:
        return Check("Embeddings", "ok", f"{EMBEDDINGS_MODEL} ready on http://127.0.0.1:11434")
    return Check(
        "Embeddings", "warn", f"{EMBEDDINGS_MODEL} not downloaded: run `uv run poe embeddings-up`"
    )


def format_report(checks: Sequence[Check]) -> str:
    width = max(len(item.name) for item in checks)
    return "\n".join(f"{ICONS[item.status]} {item.name:<{width}}  {item.detail}" for item in checks)


def _run(command: list[str], timeout: float = COMMAND_TIMEOUT) -> str:
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=True,
    ).stdout.strip()


def _port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def check_ports() -> Check:
    busy = [port for port in DEV_SERVER_PORTS if not _port_free(port)]
    if busy:
        return Check(
            "Ports",
            "warn",
            f"{', '.join(map(str, busy))} already in use (a dev server left running? "
            "`uv run poe dev-stop`)",
        )
    return Check("Ports", "ok", f"{', '.join(map(str, DEV_SERVER_PORTS))} free")


def check_dependencies(root: Path = ROOT) -> Check:
    missing = [
        hint
        for path, hint in ((".venv", "`uv sync`"), ("node_modules", "`pnpm install`"))
        if not (root / path).exists()
    ]
    if missing:
        return Check("Dependencies", "fail", f"run {' and '.join(missing)}")
    return Check("Dependencies", "ok", ".venv and node_modules present")


def _applied_revision(database: str) -> str | None:
    try:
        output = _run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "db",
                "psql",
                "-U",
                "app",
                "-d",
                database,
                "-tAc",
                "SELECT version_num FROM alembic_version",
            ]
        )
    except OSError, subprocess.SubprocessError:
        return None
    return output.splitlines()[0] if output else None


def _schema_drift() -> Check:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(ROOT / "pyproject.toml"), "check"],
            cwd=ROOT,
            env=environment(),
            capture_output=True,
            text=True,
            timeout=DRIFT_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return drift_check(None, "")
    except OSError:
        return drift_check(1, "")
    return drift_check(result.returncode, result.stdout + result.stderr)


def check_database() -> list[Check]:
    health = _run(["docker", "compose", "ps", "--format", "{{.Health}}", "db"])
    if health != "healthy":
        try:
            owner: PortOwner | None = find_postgres_port_owner(ROOT)
        except OSError, subprocess.SubprocessError:
            owner = None
        return [stopped_database_check(owner)]
    heads = head_revisions([path.read_text(encoding="utf-8") for path in MIGRATIONS.glob("*.py")])
    with ThreadPoolExecutor(max_workers=3) as executor:
        applied = dict(
            zip(
                ("app", "app_test", "app_e2e"),
                executor.map(_applied_revision, ("app", "app_test", "app_e2e")),
                strict=True,
            )
        )
    migrations = [migrations_check(name, revision, heads) for name, revision in applied.items()]
    app_pending = migrations[0].status == "fail"
    schema = (
        Check("Schema", "warn", "not compared: run `uv run poe db-migrate` first")
        if app_pending
        else _schema_drift()
    )
    return [Check("PostgreSQL", "ok", "db container healthy"), *migrations, schema]


def check_embeddings() -> Check:
    try:
        health = _run(
            [
                "docker",
                "compose",
                "--profile",
                "embeddings",
                "ps",
                "--format",
                "{{.Health}}",
                "ollama",
            ]
        )
        models = (
            _run(["docker", "compose", "exec", "-T", "ollama", "ollama", "list"])
            if health == "healthy"
            else ""
        )
    except OSError, subprocess.SubprocessError:
        return embeddings_check("", "")
    return embeddings_check(health, models)


def check_docker() -> list[Check]:
    try:
        version = _run(["docker", "info", "--format", "{{.ServerVersion}}"])
    except OSError, subprocess.SubprocessError:
        version = ""
    if not version:
        # A stuck Docker Desktop answers `docker info` with no version and exit code 0.
        return [Check("Docker", "fail", "engine unreachable: run `uv run poe db-up`")]
    with ThreadPoolExecutor(max_workers=2) as executor:
        database = executor.submit(check_database)
        embeddings = executor.submit(check_embeddings)
        try:
            database_checks = database.result()
        except OSError, subprocess.SubprocessError:
            database_checks = [stopped_database_check(None)]
        return [Check("Docker", "ok", f"engine {version}"), *database_checks, embeddings.result()]


def run_preflight(root: Path = ROOT) -> list[Check]:
    env_file = root / ".env"
    env_content = env_file.read_text(encoding="utf-8") if env_file.exists() else None
    with ThreadPoolExecutor(max_workers=2) as executor:
        docker = executor.submit(check_docker)
        ports = executor.submit(check_ports)
        return [
            check_python(sys.version_info[:3]),
            check_dependencies(root),
            check_env_content(env_content),
            *docker.result(),
            ports.result(),
        ]


def main() -> int:
    checks = run_preflight()
    print(format_report(checks))
    failed = any(item.status == "fail" for item in checks)
    print("\nEnvironment incomplete." if failed else "\nReady to build.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
