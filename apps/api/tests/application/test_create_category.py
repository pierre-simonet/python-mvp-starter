from support.category_builder import a_category
from support.fixtures import FIXED_NOW, fixed_clock, sequential_ids, uuid_n
from support.in_memory_category_repository import InMemoryCategoryRepository

from api.application.category.create_category import (
    CreateCategory,
    CreateCategoryCommand,
    NameTaken,
)
from api.domain.category.category import Category, CategoryId, InvalidName
from api.domain.shared.result import Err, Ok


def use_case(repository: InMemoryCategoryRepository) -> CreateCategory:
    return CreateCategory(categories=repository, clock=fixed_clock, ids=sequential_ids())


def test_creates_and_stores_a_category() -> None:
    repository = InMemoryCategoryRepository()

    result = use_case(repository)(CreateCategoryCommand(name="Sales", kind="income"))

    expected = Category(id=CategoryId(uuid_n(1)), name="Sales", kind="income", created_at=FIXED_NOW)
    assert result == Ok(expected)
    assert repository.list_recent(limit=10) == (expected,)


def test_rejects_a_name_already_taken_ignoring_case() -> None:
    repository = InMemoryCategoryRepository((a_category(name="Rent"),))

    result = use_case(repository)(CreateCategoryCommand(name="  RENT ", kind="expense"))

    assert result == Err(NameTaken(name="RENT"))


def test_rejects_an_invalid_name_without_storing_anything() -> None:
    repository = InMemoryCategoryRepository()

    result = use_case(repository)(CreateCategoryCommand(name=" ", kind="expense"))

    assert result == Err(InvalidName(reason="empty"))
    assert repository.list_recent(limit=10) == ()
