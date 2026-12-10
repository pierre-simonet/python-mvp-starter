import re
from typing import Final

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

_SCHEME: Final = re.compile(r"^postgres(?:ql)?(?:\+psycopg)?://")


def to_sqlalchemy_url(url: str) -> str:
    """`postgresql://…` (the .env form) → `postgresql+psycopg://…` (psycopg 3 driver)."""
    if _SCHEME.match(url) is None:
        raise ValueError("Not a PostgreSQL URL (expected postgresql://).")
    return _SCHEME.sub("postgresql+psycopg://", url, count=1)


def create_database(url: str, *, timezone: str | None = None) -> Engine:
    """A pooled engine. `hide_parameters`: a SQL error never carries the row's values.

    `timezone` sets the session time zone (the integration tests run west of UTC).
    """
    connect_args: dict[str, object] = {"connect_timeout": 5}
    if timezone is not None:
        connect_args["options"] = f"-c timezone={timezone}"
    return create_engine(
        to_sqlalchemy_url(url),
        pool_size=10,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args=connect_args,
    )


def is_database_up(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Expected failure (database stopped): reported by /api/health, not re-raised.
        return False
    return True
