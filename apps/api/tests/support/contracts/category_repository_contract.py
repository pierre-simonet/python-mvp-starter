"""The CategoryRepository port contract, run against the in-memory fake (unit) and the
SQLAlchemy adapter (integration): a fake can never silently drift from PostgreSQL.

Not a `test_*.py` module: pytest only runs it through the `Test…` classes that subclass it and
define the `repository` fixture. Seeding goes through the port only.
"""

from datetime import UTC, datetime

import pytest

from api.application.category.category_repository import CategoryRepository
from api.domain.category.category import CategoryId
from support.category_builder import a_category
from support.fixtures import uuid_n


class CategoryRepositoryContract:
    @pytest.fixture
    def repository(self) -> CategoryRepository:
        raise NotImplementedError("Define the `repository` fixture in the subclass.")

    def test_stores_a_category_and_reads_it_back_unchanged(
        self, repository: CategoryRepository
    ) -> None:
        category = a_category()

        assert repository.add(category) == "added"
        assert repository.list_recent(limit=10) == (category,)

    def test_reports_a_name_taken_ignoring_case_and_keeps_the_first(
        self, repository: CategoryRepository
    ) -> None:
        first = a_category(name="Rent")
        repository.add(first)

        outcome = repository.add(a_category(id=CategoryId(uuid_n(2)), name="RENT"))

        assert outcome == "name_taken"
        assert repository.list_recent(limit=10) == (first,)

    def test_lists_nothing_when_there_is_no_category(self, repository: CategoryRepository) -> None:
        assert repository.list_recent(limit=10) == ()

    def test_lists_the_most_recent_first_within_the_limit(
        self, repository: CategoryRepository
    ) -> None:
        for month, name in enumerate(["January", "February", "March"], start=1):
            repository.add(
                a_category(
                    id=CategoryId(uuid_n(10 + month)),
                    name=name,
                    created_at=datetime(2026, month, 1, tzinfo=UTC),
                )
            )

        listed = repository.list_recent(limit=2)

        assert [category.name for category in listed] == ["March", "February"]

    def test_breaks_a_tie_on_the_creation_date_by_ascending_id(
        self, repository: CategoryRepository
    ) -> None:
        repository.add(a_category(id=CategoryId(uuid_n(0xB)), name="B"))
        repository.add(a_category(id=CategoryId(uuid_n(0xA)), name="A"))

        listed = repository.list_recent(limit=10)

        assert [category.name for category in listed] == ["A", "B"]
