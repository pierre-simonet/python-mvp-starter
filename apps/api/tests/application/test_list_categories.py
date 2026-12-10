from datetime import UTC, datetime

from support.category_builder import a_category
from support.fixtures import uuid_n
from support.in_memory_category_repository import InMemoryCategoryRepository

from api.application.category.list_categories import DEFAULT_CATEGORY_LIMIT, ListCategories
from api.domain.category.category import CategoryId


def test_returns_the_most_recent_categories_first() -> None:
    older = a_category(name="Rent", created_at=datetime(2026, 1, 1, tzinfo=UTC))
    newer = a_category(
        id=CategoryId(uuid_n(2)), name="Sales", created_at=datetime(2026, 2, 1, tzinfo=UTC)
    )
    list_categories = ListCategories(categories=InMemoryCategoryRepository((older, newer)))

    assert list_categories() == (newer, older)


def test_caps_the_number_of_results() -> None:
    many = tuple(
        a_category(id=CategoryId(uuid_n(index)), name=f"Category {index}")
        for index in range(DEFAULT_CATEGORY_LIMIT + 5)
    )
    list_categories = ListCategories(categories=InMemoryCategoryRepository(many))

    assert len(list_categories()) == DEFAULT_CATEGORY_LIMIT
