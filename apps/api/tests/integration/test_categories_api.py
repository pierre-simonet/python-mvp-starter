"""Server-side end to end: HTTP -> use case -> SQLAlchemy -> PostgreSQL (app_test)."""

from sqlalchemy import Engine
from support.app_factory import build_test_app, client_for

from api.http.schemas.category import CategoryListDto
from api.infrastructure.category.sqlalchemy_category_repository import (
    SqlAlchemyCategoryRepository,
)
from api.infrastructure.db.database import is_database_up


def test_creates_then_lists_a_category(clean_engine: Engine) -> None:
    client = client_for(build_test_app(categories=SqlAlchemyCategoryRepository(clean_engine)))

    created = client.post("/api/categories", json={"name": "Subscriptions", "kind": "expense"})
    listed = client.get("/api/categories")

    assert created.status_code == 201
    assert (
        CategoryListDto.model_validate(listed.json())
        .items[0]
        .model_dump(by_alias=True, mode="json")
        == created.json()
    )


def test_detects_that_the_database_answers(engine: Engine) -> None:
    assert is_database_up(engine) is True
