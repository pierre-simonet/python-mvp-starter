"""HTTP entry point of the reference slice: translates HTTP <-> use cases, no business logic."""

from typing import assert_never

from fastapi import APIRouter

from api.application.category.create_category import (
    CreateCategory,
    CreateCategoryCommand,
    CreateCategoryError,
    NameTaken,
)
from api.application.category.list_categories import ListCategories
from api.domain.category.category import Category, InvalidName
from api.domain.shared.result import Err, Ok
from api.http.problem import ProblemError, problem_responses
from api.http.schemas.category import CategoryDto, CategoryListDto, CreateCategoryRequest
from api.infrastructure.system.logger import Log


def category_routes(
    *, create_category: CreateCategory, list_categories: ListCategories, logger: Log
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/categories")
    def get_categories() -> CategoryListDto:
        return CategoryListDto(items=tuple(_to_dto(category) for category in list_categories()))

    @router.post("/api/categories", status_code=201, responses=problem_responses(400, 409, 422))
    def post_category(body: CreateCategoryRequest) -> CategoryDto:
        match create_category(CreateCategoryCommand(name=body.name, kind=body.kind)):
            case Ok(value=category):
                # Business event: identifiers and closed values only, never user free text.
                logger.info("category created", category_id=str(category.id), kind=category.kind)
                return _to_dto(category)
            case Err(error=error):
                raise _to_problem(error)

    return router


def _to_dto(category: Category) -> CategoryDto:
    return CategoryDto(
        id=category.id, name=category.name, kind=category.kind, created_at=category.created_at
    )


def _to_problem(error: CreateCategoryError) -> ProblemError:
    match error:
        case NameTaken(name=name):
            return ProblemError(409, "Name already taken", f'Category "{name}" already exists.')
        case InvalidName(reason=reason):
            return ProblemError(422, "Invalid name", f"Reason: {reason}.")
        case unreachable:
            assert_never(unreachable)
