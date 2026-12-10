from api.application.category.category_repository import AddCategoryOutcome
from api.domain.category.category import Category


class InMemoryCategoryRepository:
    """In-memory fake that reproduces the port contract, case-insensitive uniqueness included.

    The contract suite (support/contracts/) proves it behaves like the SQLAlchemy adapter.
    """

    def __init__(self, initial: tuple[Category, ...] = ()) -> None:
        self._categories = initial

    def add(self, category: Category) -> AddCategoryOutcome:
        name = category.name.lower()
        if any(existing.name.lower() == name for existing in self._categories):
            return "name_taken"
        self._categories = (*self._categories, category)
        return "added"

    def list_recent(self, *, limit: int) -> tuple[Category, ...]:
        by_id = sorted(self._categories, key=lambda category: category.id)
        newest_first = sorted(by_id, key=lambda category: category.created_at, reverse=True)
        return tuple(newest_first[:limit])
