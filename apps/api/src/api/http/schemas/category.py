"""Wire format of the `category` module (reference slice)."""

from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, Field

from api.application.category.list_categories import DEFAULT_CATEGORY_LIMIT
from api.domain.category.category import CATEGORY_NAME_MAX_LENGTH, CategoryKind
from api.http.schemas.wire import StrictRequest, WireModel


class CreateCategoryRequest(StrictRequest):
    """Body of POST /api/categories.

    Shape only: the name is not trimmed here. The domain trims it and owns the rule, so a
    blank name gets the domain's 422, not a 400.
    """

    name: Annotated[str, Field(min_length=1, max_length=CATEGORY_NAME_MAX_LENGTH)]
    kind: CategoryKind


class CategoryDto(WireModel):
    id: UUID
    name: str
    kind: CategoryKind
    created_at: AwareDatetime


class CategoryListDto(WireModel):
    items: Annotated[tuple[CategoryDto, ...], Field(max_length=DEFAULT_CATEGORY_LIMIT)]
