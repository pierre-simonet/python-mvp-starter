"""The test database (app_test): reachability, migrations, cleanup."""

import os
from pathlib import Path
from typing import Final

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.util.exc import CommandError
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError

from api.infrastructure.db.database import create_database

# Local credentials from docker-compose.yml: not a secret.
TEST_DATABASE_URL: Final = os.environ.get(
    "DATABASE_URL_TEST", "postgresql://app:app@127.0.0.1:5432/app_test"
)
# West of UTC on purpose: a naive datetime or a day computed in local time fails here.
TEST_TIME_ZONE: Final = "America/New_York"
PYPROJECT: Final = Path(__file__).resolve().parents[4] / "pyproject.toml"


def create_test_engine() -> Engine:
    return create_database(TEST_DATABASE_URL, timezone=TEST_TIME_ZONE)


def alembic_config(engine_connection: object) -> AlembicConfig:
    config = AlembicConfig(toml_file=str(PYPROJECT))
    config.attributes["connection"] = engine_connection
    return config


def prepare(engine: Engine) -> None:
    """Checks that PostgreSQL answers, then migrates app_test to the latest revision."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as error:
        raise RuntimeError(
            "PostgreSQL is unreachable for the integration tests: run `uv run poe db-up`."
        ) from error
    with engine.begin() as connection:
        try:
            command.upgrade(alembic_config(connection), "head")
        except CommandError as error:
            raise explain_migration_error(error, engine.url.render_as_string()) from error


def explain_migration_error(error: Exception, url: str) -> Exception:
    """Every project from this template publishes 127.0.0.1:5432: an unknown revision in
    app_test most likely means another project's PostgreSQL answered."""
    if "Can't locate revision" not in str(error):
        return error
    host = url.rsplit("@", maxsplit=1)[-1].split("/", maxsplit=1)[0]
    return RuntimeError(
        f"app_test holds a migration this repo does not have: {host} is probably another "
        "project's PostgreSQL. Check `docker ps` and `uv run poe preflight`."
    )


def truncate_all(engine: Engine) -> None:
    """Empties every business table (not Alembic's): each test starts from a clean database."""
    with engine.begin() as connection:
        names = connection.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
            )
        ).scalars()
        tables = ", ".join(f'"{name}"' for name in names)
        if tables:
            connection.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
