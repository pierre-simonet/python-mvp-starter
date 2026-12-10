"""Errors as application/problem+json (RFC 9457). No internal detail (stack, SQL, path) leaks
out: it goes to the logs. Every problem body repeats the request ID as `requestId`."""

from typing import Final

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from api.http.schemas.problem import ProblemDto
from api.infrastructure.system.log_context import current_request_id

PROBLEM_CONTENT_TYPE: Final = "application/problem+json"

_TITLES: Final = {
    404: "Resource not found",
    405: "Method not allowed",
    413: "Request body too large",
}


class ProblemError(Exception):
    """Raised by a route to answer with a problem: the HTTP translation of a business error."""

    def __init__(self, status: int, title: str, detail: str | None = None) -> None:
        super().__init__(title)
        self.status = status
        self.title = title
        self.detail = detail


class BodyTooLargeError(HTTPException):
    """An HTTPException, so FastAPI's body parsing lets it through as a 413."""

    def __init__(self) -> None:
        super().__init__(status_code=413, detail=_TITLES[413])


def problem_response(status: int, title: str, detail: str | None = None) -> JSONResponse:
    body = ProblemDto(
        type="about:blank",
        title=title,
        status=status,
        detail=detail,
        request_id=current_request_id(),
    )
    return JSONResponse(
        body.model_dump(by_alias=True, exclude_none=True),
        status_code=status,
        media_type=PROBLEM_CONTENT_TYPE,
    )


def problem_responses(*statuses: int) -> dict[int | str, dict[str, object]]:
    """The `responses=` of a route: these statuses answer with a problem body."""
    return {status: {"model": ProblemDto} for status in statuses}


def handle_problem(_request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, ProblemError):
        return problem_response(error.status, error.title, error.detail)
    return handle_unexpected(error)


def handle_validation(_request: Request, error: Exception) -> JSONResponse:
    """The request's shape is wrong (FastAPI's 422 by default): a 400, as the contract says."""
    if not isinstance(error, RequestValidationError):
        return handle_unexpected(error)
    issues = "; ".join(
        f"/{'/'.join(str(part) for part in issue.get('loc', ())[1:])} {issue.get('msg', '')}"
        for issue in error.errors()
    )
    return problem_response(400, "Invalid request", issues)


def handle_http(_request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, HTTPException):
        return handle_unexpected(error)
    return problem_response(error.status_code, _TITLES.get(error.status_code, str(error.detail)))


def handle_unexpected(_error: Exception) -> JSONResponse:
    return problem_response(500, "Internal error")
