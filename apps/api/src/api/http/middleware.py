"""The ASGI middleware every request goes through, outermost first:

- a request ID of our own (an incoming `x-request-id` is never trusted: log injection), sent back
  in the `x-request-id` header and bound to every log line written while serving the request;
- security headers;
- body size limits, checked on `content-length` and again while the body streams in;
- one `request completed` line per request: method, path (no query string), status, duration;
- any unexpected error becomes a generic 500 problem, its details in the logs only.
"""

import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.http.problem import BodyTooLargeError, problem_response
from api.infrastructure.system.log_context import request_context
from api.infrastructure.system.logger import Log

REQUEST_ID_HEADER: Final = "x-request-id"
DEFAULT_BODY_LIMIT: Final = 1_048_576

SECURITY_HEADERS: Final = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    # The API serves JSON only: nothing may load from it, nothing may frame it.
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
}


@dataclass(frozen=True, slots=True, kw_only=True)
class BodyLimits:
    default: int = DEFAULT_BODY_LIMIT
    by_path: Mapping[str, int]

    def for_path(self, path: str) -> int:
        return self.by_path.get(path, self.default)


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, *, logger: Log, body_limits: BodyLimits) -> None:
        self.app = app
        self.logger = logger
        self.body_limits = body_limits

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = str(uuid.uuid4())
        started = time.perf_counter()
        response = _ResponseState()

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                response.status = message["status"]
                response.started = True
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
            await send(message)

        limit = self.body_limits.for_path(scope["path"])
        with request_context(request_id):
            try:
                await self._serve_within_limit(scope, receive, send_with_headers, limit)
            except BodyTooLargeError as error:
                if response.started:
                    raise
                await _send_problem(scope, receive, send_with_headers, error.status_code)
            except Exception:
                self.logger.exception("unhandled error")
                if response.started:
                    raise
                await _send_problem(scope, receive, send_with_headers, 500)
            finally:
                self.logger.info(
                    "request completed",
                    method=scope["method"],
                    path=scope["path"],
                    status=response.status,
                    duration_ms=round((time.perf_counter() - started) * 1000, 1),
                )

    async def _serve_within_limit(
        self, scope: Scope, receive: Receive, send: Send, limit: int
    ) -> None:
        if _declared_length(scope) > limit:
            raise BodyTooLargeError
        await self.app(scope, _limited(receive, limit), send)


class _ResponseState:
    def __init__(self) -> None:
        self.status = 500
        self.started = False


def _declared_length(scope: Scope) -> int:
    raw = Headers(scope=scope).get("content-length", "0")
    return int(raw) if raw.isdigit() else 0


def _limited(receive: Receive, limit: int) -> Receive:
    received = 0

    async def receive_within_limit() -> Message:
        nonlocal received
        message = await receive()
        if message["type"] == "http.request":
            received += len(message.get("body", b""))
            if received > limit:
                raise BodyTooLargeError
        return message

    return receive_within_limit


async def _send_problem(scope: Scope, receive: Receive, send: Send, status: int) -> None:
    title = "Request body too large" if status == 413 else "Internal error"  # noqa: PLR2004
    await problem_response(status, title)(scope, receive, send)
