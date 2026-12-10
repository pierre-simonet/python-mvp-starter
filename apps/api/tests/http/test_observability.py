from typing import Any

import pytest
from support.app_factory import build_test_app, client_for
from support.memory_logger import memory_logger

from api.application.shared.map_settled import map_settled
from api.infrastructure.system.log_context import current_request_id

REPORT = {
    "source": "render",
    "message": "Cannot read properties of undefined",
    "path": "/",
    "stack": "TypeError: Cannot read properties of undefined\n    at ItemList",
}


class TestClientErrorReports:
    def test_writes_a_report_to_the_logs_with_its_request_id(self) -> None:
        logger, lines = memory_logger()
        client = client_for(build_test_app(logger=logger))

        response = client.post("/api/client-errors", json=REPORT)

        assert response.status_code == 204
        assert response.content == b""
        line = next(line for line in lines if line["event"] == "client error")
        assert line["level"] == "warning"
        assert line["client_error"] == REPORT
        assert line["request_id"] == response.headers["x-request-id"]

    @pytest.mark.parametrize(
        "payload",
        [
            {**REPORT, "message": ""},
            {**REPORT, "message": "   "},
            {**REPORT, "message": "x" * 1001},
            {**REPORT, "source": "other"},
            {**REPORT, "userEmail": "someone@example.com"},
            {**REPORT, "path": "/?email=someone@example.com"},
        ],
    )
    def test_rejects_an_invalid_report_without_logging_it(self, payload: dict[str, Any]) -> None:
        logger, lines = memory_logger()
        client = client_for(build_test_app(logger=logger))

        response = client.post("/api/client-errors", json=payload)

        assert response.status_code == 400
        assert not any(line["event"] == "client error" for line in lines)

    def test_refuses_an_oversized_body_before_parsing_it(self) -> None:
        response = client_for(build_test_app()).post(
            "/api/client-errors", json={**REPORT, "stack": "x" * 20_000}
        )

        assert response.status_code == 413
        assert response.json()["title"] == "Request body too large"

    def test_refuses_an_oversized_body_sent_without_a_length(self) -> None:
        def chunks():
            yield b'{"source": "render", "stack": "'
            for _ in range(20):
                yield b"x" * 1000
            yield b'"}'

        response = client_for(build_test_app()).post(
            "/api/client-errors", content=chunks(), headers={"content-type": "application/json"}
        )

        assert response.status_code == 413


class TestLogs:
    def test_logs_the_method_and_path_of_a_request_not_its_query_string(self) -> None:
        logger, lines = memory_logger()
        client = client_for(build_test_app(logger=logger))

        client.get("/api/health?email=someone@example.com")

        line = next(line for line in lines if line["event"] == "request completed")
        assert (line["method"], line["path"], line["status"]) == ("GET", "/api/health", 200)
        assert "someone@example.com" not in str(lines)

    def test_adapters_lines_carry_the_request_id_even_from_worker_threads(self) -> None:
        logger, lines = memory_logger()
        app = build_test_app(logger=logger)

        # Stands for an adapter (the Claude client) fanning out calls with map_settled.
        def probe() -> dict[str, bool]:
            map_settled([1, 2, 3], 2, lambda item: logger.info("from an adapter", item=item))
            return {"ok": True}

        app.add_api_route("/probe", probe)

        response = client_for(app).get("/probe")

        adapter_lines = [line for line in lines if line["event"] == "from an adapter"]
        assert len(adapter_lines) == 3
        assert {line["request_id"] for line in adapter_lines} == {response.headers["x-request-id"]}

    def test_there_is_no_request_id_outside_a_request(self) -> None:
        assert current_request_id() is None
