from typing import Literal, Protocol

from api.domain.category.category import Category

type AddCategoryOutcome = Literal["added", "name_taken"]
"""`name_taken`: name uniqueness (case-insensitive) is guaranteed by the database."""


class CategoryRepository(Protocol):
    def add(self, category: Category) -> AddCategoryOutcome: ...

    def list_recent(self, *, limit: int) -> tuple[Category, ...]:
        """Most recent first; ties broken by ascending id."""
        ...
