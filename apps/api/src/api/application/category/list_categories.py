from dataclasses import dataclass
from typing import Final

from api.application.category.category_repository import CategoryRepository
from api.domain.category.category import Category

DEFAULT_CATEGORY_LIMIT: Final = 100


@dataclass(frozen=True, slots=True, kw_only=True)
class ListCategories:
    categories: CategoryRepository

    def __call__(self) -> tuple[Category, ...]:
        return self.categories.list_recent(limit=DEFAULT_CATEGORY_LIMIT)
