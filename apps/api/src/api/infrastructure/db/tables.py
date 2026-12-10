"""The schema as SQLAlchemy Core tables: what the adapters query, and what `uv run poe db-new`
compares with the database to write a migration (Alembic autogenerate).

Change a table here first, then `uv run poe db-new <name>`, read and fix the generated
migration (autogenerate misses CHECK constraints and some indexes), then `uv run poe db-migrate`.
"""

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Index,
    MetaData,
    Table,
    Text,
    Uuid,
    func,
    text,
)

# Stable constraint names: a migration can drop or alter them by name.
metadata = MetaData(
    naming_convention={
        "ix": "%(table_name)s_%(column_0_N_name)s_idx",
        "uq": "%(table_name)s_%(column_0_N_name)s_key",
        "ck": "%(table_name)s_%(constraint_name)s_check",
        "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
        "pk": "%(table_name)s_pkey",
    }
)

category = Table(
    "category",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("uuidv7()")),
    Column("name", Text, nullable=False),
    # Text + CHECK rather than a PostgreSQL enum: adding a value needs no ALTER TYPE.
    Column("kind", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("kind IN ('income', 'expense')", name="kind"),
)

# Case-insensitive uniqueness: the database decides, with no race between a check and the insert.
category_name_key = Index("category_name_key", func.lower(category.c.name), unique=True)
