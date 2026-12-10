"""The API's OpenAPI document, built without a database: `uv run poe contracts-gen` writes it to
contracts/openapi.json, then generates the web app's zod schemas from it."""

import json
from typing import Any

from api.application.category.category_repository import AddCategoryOutcome
from api.application.category.create_category import CreateCategory
from api.application.category.list_categories import ListCategories
from api.domain.category.category import Category
from api.http.app import AppDependencies, build_app
from api.infrastructure.system.logger import silent_logger
from api.infrastructure.system.system import system_clock, uuid_generator


class _NoRepository:
    """Never called: building the document only reads the routes and their schemas."""

    def add(self, category: Category) -> AddCategoryOutcome:
        raise NotImplementedError(category)

    def list_recent(self, *, limit: int) -> tuple[Category, ...]:
        raise NotImplementedError(limit)


def openapi_document() -> dict[str, Any]:
    categories = _NoRepository()
    app = build_app(
        AppDependencies(
            logger=silent_logger(),
            check_database=lambda: False,
            optional_checks={},
            create_category=CreateCategory(
                categories=categories, clock=system_clock, ids=uuid_generator
            ),
            list_categories=ListCategories(categories=categories),
        )
    )
    return app.openapi()


def openapi_json() -> str:
    return json.dumps(openapi_document(), indent=2, ensure_ascii=False) + "\n"
