import json

from api.export_openapi import openapi_document, openapi_json


def test_declares_problem_bodies_instead_of_fastapis_validation_errors() -> None:
    document = openapi_document()

    post = document["paths"]["/api/categories"]["post"]
    assert set(post["responses"]) == {"201", "400", "409", "422"}
    assert "ProblemDto" in json.dumps(post["responses"]["422"])
    assert "HTTPValidationError" not in json.dumps(document)


def test_publishes_strict_request_bodies_in_camel_case() -> None:
    schemas = openapi_document()["components"]["schemas"]

    assert schemas["CreateCategoryRequest"]["additionalProperties"] is False
    assert "createdAt" in schemas["CategoryDto"]["properties"]


def test_serializes_to_stable_json() -> None:
    assert openapi_json() == openapi_json()
    assert openapi_json().endswith("}\n")
