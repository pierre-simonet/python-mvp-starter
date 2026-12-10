from alembic import command
from sqlalchemy import Engine
from support.database import alembic_config


def test_tables_py_and_the_migrations_agree(engine: Engine) -> None:
    """`uv run poe db-check`: a table changed without its migration fails here."""
    with engine.begin() as connection:
        command.check(alembic_config(connection))


def test_every_migration_rolls_back_and_reapplies(engine: Engine) -> None:
    with engine.begin() as connection:
        config = alembic_config(connection)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
