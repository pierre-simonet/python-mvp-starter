"""The request being served, for every log line written while serving it.

The HTTP middleware runs each request inside `request_context(request_id)`: every logger then
adds `request_id` to its lines, in the route, in the use case's adapters and in the worker
threads they start (FastAPI and `map_settled` copy the context into their threads).
"""

from collections.abc import Generator
from contextlib import contextmanager

import structlog


@contextmanager
def request_context(request_id: str) -> Generator[None]:
    with structlog.contextvars.bound_contextvars(request_id=request_id):
        yield


def current_request_id() -> str | None:
    """The ID of the request being served, or None outside a request (startup, scripts)."""
    value = structlog.contextvars.get_contextvars().get("request_id")
    return value if isinstance(value, str) else None
