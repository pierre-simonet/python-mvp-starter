"""Receives the errors the browser could not handle and writes them to the API logs, next to the
server's own lines. The report is validated and bounded by its schema; the body limit
(CLIENT_ERROR_BODY_LIMIT, applied by the middleware) refuses anything bigger before parsing.

Not rate limited: fine for a local MVP. Add a rate limit before any public exposure.
"""

from typing import Final

from fastapi import APIRouter, Response

from api.http.problem import problem_responses
from api.http.schemas.client_error import ClientErrorReport
from api.infrastructure.system.logger import Log

CLIENT_ERRORS_PATH: Final = "/api/client-errors"
CLIENT_ERROR_BODY_LIMIT: Final = 16_384
"""A valid report is at most about 6 KB."""


def client_error_routes(*, logger: Log) -> APIRouter:
    router = APIRouter()

    @router.post(
        CLIENT_ERRORS_PATH,
        status_code=204,
        response_class=Response,
        responses=problem_responses(400, 413),
    )
    def report_client_error(body: ClientErrorReport) -> Response:
        logger.warning("client error", client_error=body.model_dump(exclude_none=True))
        return Response(status_code=204)

    return router
