import re

from fastapi.testclient import TestClient
from support.app_factory import build_test_app, client_for
from support.memory_logger import memory_logger

from api.http.schemas.health import HealthDto
from api.http.schemas.problem import ProblemDto

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def test_health_is_200_when_the_database_answers() -> None:
    client = client_for(build_test_app(database_up=True))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert HealthDto.model_validate(response.json()) == HealthDto(
        status="ok", database="up", optional={}
    )


def test_health_is_503_when_the_database_is_down() -> None:
    client = client_for(build_test_app(database_up=False))

    response = client.get("/api/health")

    assert response.status_code == 503
    health = HealthDto.model_validate(response.json())
    assert (health.status, health.database) == ("degraded", "down")


def test_health_stays_200_but_degraded_when_an_optional_dependency_is_down() -> None:
    client = client_for(
        build_test_app(optional_checks={"claude": lambda: True, "embeddings": lambda: False})
    )

    response = client.get("/api/health")

    assert response.status_code == 200
    assert HealthDto.model_validate(response.json()) == HealthDto(
        status="degraded", database="up", optional={"claude": "up", "embeddings": "down"}
    )


def test_health_counts_a_check_that_raises_as_down_without_failing() -> None:
    def failing_check() -> bool:
        raise ConnectionError("connection refused")

    client = client_for(build_test_app(optional_checks={"embeddings": failing_check}))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert HealthDto.model_validate(response.json()).optional == {"embeddings": "down"}


def test_answers_an_unknown_route_with_a_404_problem() -> None:
    response = client_for(build_test_app()).get("/api/nope")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert ProblemDto.model_validate(response.json()).title == "Resource not found"


def test_answers_a_wrong_method_with_a_405_problem() -> None:
    response = client_for(build_test_app()).delete("/api/health")

    assert response.status_code == 405
    assert ProblemDto.model_validate(response.json()).status == 405


def test_hides_the_details_of_an_unexpected_error_behind_a_500() -> None:
    app = build_test_app()

    # A test-only route: this test doesn't depend on any business module.
    def failing_route() -> None:
        raise RuntimeError("SQL connection lost: secret")

    app.add_api_route("/api/test-failure", failing_route)

    response = client_for(app).get("/api/test-failure")

    assert response.status_code == 500
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal error",
        "status": 500,
        "requestId": response.headers["x-request-id"],
    }
    assert "secret" not in response.text


def test_gives_every_response_a_request_id_repeated_in_problem_bodies() -> None:
    client = client_for(build_test_app())

    ok = client.get("/api/health")
    not_found = client.get("/api/nope")

    assert UUID.fullmatch(ok.headers["x-request-id"])
    assert not_found.headers["x-request-id"] != ok.headers["x-request-id"]
    assert (
        ProblemDto.model_validate(not_found.json()).request_id
        == (not_found.headers["x-request-id"])
    )


def test_ignores_a_request_id_sent_by_the_client_and_logs_its_own() -> None:
    logger, lines = memory_logger()
    client = client_for(build_test_app(logger=logger))

    response = client.get("/api/health", headers={"x-request-id": "forged-line"})

    request_id = response.headers["x-request-id"]
    assert UUID.fullmatch(request_id)
    assert lines
    assert all(line["request_id"] == request_id for line in lines)


def test_adds_the_security_headers() -> None:
    response = client_for(build_test_app()).get("/api/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_runs_the_shutdown_hook_when_the_app_stops() -> None:
    stopped: list[bool] = []

    with TestClient(build_test_app(on_shutdown=lambda: stopped.append(True))):
        assert stopped == []

    assert stopped == [True]


def test_stops_cleanly_without_a_shutdown_hook() -> None:
    with TestClient(build_test_app()) as client:
        assert client.get("/api/health").status_code == 200
