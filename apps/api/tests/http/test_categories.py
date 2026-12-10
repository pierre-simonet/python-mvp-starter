from typing import Any

import pytest
from support.app_factory import build_test_app, client_for
from support.category_builder import a_category
from support.in_memory_category_repository import InMemoryCategoryRepository
from support.memory_logger import memory_logger

from api.http.schemas.category import CategoryDto, CategoryListDto
from api.http.schemas.problem import ProblemDto


@pytest.fixture
def client():
    return client_for(
        build_test_app(categories=InMemoryCategoryRepository((a_category(name="Rent"),)))
    )


def test_get_lists_the_categories_in_the_contract_format(client) -> None:
    response = client.get("/api/categories")

    assert response.status_code == 200
    listed = CategoryListDto.model_validate(response.json())
    assert [item.name for item in listed.items] == ["Rent"]
    assert response.json()["items"][0]["createdAt"].endswith("Z")


def test_post_creates_a_category_and_returns_201(client) -> None:
    response = client.post("/api/categories", json={"name": "Sales", "kind": "income"})

    assert response.status_code == 201
    created = CategoryDto.model_validate(response.json())
    assert (created.name, created.kind) == ("Sales", "income")


def test_post_returns_409_when_the_name_is_taken(client) -> None:
    response = client.post("/api/categories", json={"name": "rent", "kind": "expense"})

    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")
    problem = ProblemDto.model_validate(response.json())
    assert problem.title == "Name already taken"
    assert problem.request_id == response.headers["x-request-id"]


def test_post_returns_422_when_the_name_breaks_the_business_rule(client) -> None:
    # Valid shape (one character or more), but blank once trimmed: the domain's rule.
    response = client.post("/api/categories", json={"name": "   ", "kind": "expense"})

    assert response.status_code == 422
    problem = ProblemDto.model_validate(response.json())
    assert (problem.title, problem.detail) == ("Invalid name", "Reason: empty.")


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "", "kind": "expense"},
        {"name": "Sales", "kind": "other"},
        {"name": "Sales", "kind": "income", "id": "forced"},
        {"name": "x" * 81, "kind": "income"},
        {"kind": "income"},
    ],
)
def test_post_returns_400_for_an_invalid_body(client, payload: dict[str, Any]) -> None:
    response = client.post("/api/categories", json=payload)

    assert response.status_code == 400
    problem = ProblemDto.model_validate(response.json())
    assert problem.title == "Invalid request"
    assert problem.request_id == response.headers["x-request-id"]


def test_post_returns_400_for_malformed_json(client) -> None:
    response = client.post(
        "/api/categories", content=b"{not json", headers={"content-type": "application/json"}
    )

    assert response.status_code == 400
    assert ProblemDto.model_validate(response.json()).status == 400


def test_logs_one_business_event_with_the_id_and_kind_only() -> None:
    logger, lines = memory_logger()
    client = client_for(build_test_app(logger=logger))

    response = client.post("/api/categories", json={"name": "Sales", "kind": "income"})

    events = [line for line in lines if line["event"] == "category created"]
    assert len(events) == 1
    assert events[0]["level"] == "info"
    assert events[0]["category_id"] == response.json()["id"]
    assert events[0]["kind"] == "income"
    assert "Sales" not in str(events)
