import psycopg
import pytest
from sqlalchemy import create_engine

from api.infrastructure.db.database import is_database_up, to_sqlalchemy_url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://app:app@127.0.0.1:5432/app",
        "postgres://app:app@127.0.0.1:5432/app",
        "postgresql+psycopg://app:app@127.0.0.1:5432/app",
    ],
)
def test_uses_the_psycopg_driver(url: str) -> None:
    assert to_sqlalchemy_url(url) == "postgresql+psycopg://app:app@127.0.0.1:5432/app"


def test_refuses_another_database() -> None:
    with pytest.raises(ValueError, match="PostgreSQL"):
        to_sqlalchemy_url("mysql://app@127.0.0.1/app")


def test_reports_a_database_that_does_not_answer_as_down() -> None:
    def refuse() -> psycopg.Connection:
        raise psycopg.OperationalError("connection refused")

    # A connection that fails at once: no network wait, no real database involved.
    engine = create_engine("postgresql+psycopg://", creator=refuse)

    assert is_database_up(engine) is False
