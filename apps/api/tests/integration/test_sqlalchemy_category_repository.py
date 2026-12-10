import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from support.category_builder import a_category
from support.contracts.category_repository_contract import CategoryRepositoryContract

from api.application.category.category_repository import CategoryRepository
from api.infrastructure.category.sqlalchemy_category_repository import (
    SqlAlchemyCategoryRepository,
)


class TestSqlAlchemyCategoryRepository(CategoryRepositoryContract):
    """The shared port contract: the same cases run on the in-memory fake."""

    @pytest.fixture
    def repository(self, clean_engine: Engine) -> CategoryRepository:
        return SqlAlchemyCategoryRepository(clean_engine)


# Cases only PostgreSQL can check: the schema refuses what the domain would never write.


def test_the_table_refuses_a_kind_outside_the_closed_set(clean_engine: Engine) -> None:
    with pytest.raises(IntegrityError) as raised, clean_engine.begin() as connection:
        connection.execute(text("INSERT INTO category (name, kind) VALUES ('Rent', 'transfer')"))

    assert raised.value.orig is not None
    assert getattr(raised.value.orig, "sqlstate", None) == "23514"


def test_a_duplicate_id_is_a_bug_not_a_name_taken(clean_engine: Engine) -> None:
    repository = SqlAlchemyCategoryRepository(clean_engine)
    repository.add(a_category(name="Rent"))

    with pytest.raises(IntegrityError):
        repository.add(a_category(name="Sales"))
