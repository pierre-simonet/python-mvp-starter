"""Alembic environment: `uv run poe db-migrate` and friends (scripts/db.py), and the test setup.

The test setup passes its own connection (`config.attributes["connection"]`); the commands read
`DATABASE_URL`, which scripts/db.py loads from .env.
"""

import os

from alembic import context
from sqlalchemy import Connection

from api.infrastructure.db.database import create_database
from api.infrastructure.db.tables import metadata


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def main() -> None:
    connection = context.config.attributes.get("connection")
    if isinstance(connection, Connection):
        run_migrations(connection)
        return
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("DATABASE_URL is not set: run `uv run poe env-init`, then check .env.")
    engine = create_database(url)
    try:
        with engine.connect() as own_connection:
            run_migrations(own_connection)
    finally:
        engine.dispose()


main()
