from dataclasses import dataclass

from api.application.category.category_repository import CategoryRepository
from api.application.shared.ports import Clock, IdGenerator
from api.domain.category.category import (
    Category,
    CategoryError,
    CategoryId,
    CategoryKind,
    create_category,
)
from api.domain.shared.result import Err, Ok, Result


@dataclass(frozen=True, slots=True, kw_only=True)
class CreateCategoryCommand:
    name: str
    kind: CategoryKind


@dataclass(frozen=True, slots=True, kw_only=True)
class NameTaken:
    name: str


type CreateCategoryError = CategoryError | NameTaken


@dataclass(frozen=True, slots=True, kw_only=True)
class CreateCategory:
    categories: CategoryRepository
    clock: Clock
    ids: IdGenerator

    def __call__(self, command: CreateCategoryCommand) -> Result[Category, CreateCategoryError]:
        created = create_category(
            id=CategoryId(self.ids()),
            name=command.name,
            kind=command.kind,
            created_at=self.clock(),
        )
        match created:
            case Err(error=error):
                return Err(error)
            case Ok(value=category):
                if self.categories.add(category) == "name_taken":
                    return Err(NameTaken(name=category.name))
                return Ok(category)
