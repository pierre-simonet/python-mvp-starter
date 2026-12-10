"""Application logger: structlog, one JSON line per event.

`uv run poe dev` (scripts/dev.py) shows the lines in a readable form and appends the raw JSON
lines to logs/api.ndjson, which `uv run poe llm-usage` reads.

Every line carries the `request_id` of the request being served (bound by the HTTP middleware
through structlog's context variables), including the lines written by adapters in a worker
thread: no logger needs to be passed through the ports for that.
"""

import json
import logging
import sys
import threading
import traceback
from collections.abc import Callable, Mapping
from typing import Final, Literal

import structlog
from structlog.typing import EventDict, FilteringBoundLogger, WrappedLogger

type Log = FilteringBoundLogger
type LogLevel = Literal["debug", "info", "warning", "error", "critical"]

REDACTED: Final = "[Redacted]"

# Never logged, wherever they appear in an event: tokens, cookies, API keys, passwords.
SENSITIVE_KEYS: Final = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "cookie",
        "password",
        "refresh_token",
        "secret",
        "set_cookie",
        "token",
        "x_api_key",
    }
)

_LEVELS: Final[Mapping[LogLevel, int]] = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL,
}
_MAX_DEPTH: Final = 6
_MAX_CAUSES: Final = 3
_MAX_MESSAGE_LENGTH: Final = 500
_MAX_FRAMES: Final = 15


def create_logger(*, level: LogLevel, write: Callable[[str], None] | None = None) -> Log:
    """The real logger. `write` receives each JSON line (tests pass a list's `append`)."""
    sink = write or _write_stdout
    logger: Log = structlog.wrap_logger(
        _LineLogger(sink),
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="time"),
            _render_exception,
            _redact,
            structlog.processors.JSONRenderer(serializer=_to_json),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(_LEVELS[level]),
        cache_logger_on_first_use=False,
    )
    return logger


def silent_logger() -> Log:
    """For tests and tools that need a logger and assert nothing on it."""
    return create_logger(level="critical", write=lambda _line: None)


def _redact(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    return {key: _redacted(key, value, 0) for key, value in event.items()}


def _redacted(key: object, value: object, depth: int) -> object:
    if isinstance(key, str) and key.lower().replace("-", "_") in SENSITIVE_KEYS:
        return REDACTED
    if depth >= _MAX_DEPTH:
        return value
    if isinstance(value, Mapping):
        return {k: _redacted(k, v, depth + 1) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redacted(None, item, depth + 1) for item in value]
    return value


def _render_exception(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Replaces `exc_info` with `error`: type, first line of the message, SQLSTATE, frames.

    Only the first line of a message is kept: a PostgreSQL error quotes the failing row (personal
    data, free text) in its DETAIL line, and SQLAlchemy appends the SQL and its parameters.
    """
    exc_info = event.pop("exc_info", None)
    error: BaseException | None = None
    if isinstance(exc_info, BaseException):
        error = exc_info
    elif exc_info is True:
        error = sys.exc_info()[1]
    elif isinstance(exc_info, tuple) and len(exc_info) == 3:  # noqa: PLR2004 - (type, value, tb)
        error = exc_info[1]
    if error is not None:
        event["error"] = _error_fields(error, 0)
    return event


def _error_fields(error: BaseException, depth: int) -> dict[str, object]:
    message = str(error).strip().splitlines()
    fields: dict[str, object] = {
        "type": type(error).__name__,
        "message": message[0][:_MAX_MESSAGE_LENGTH] if message else "",
        "stack": [
            f"{frame.filename}:{frame.lineno} in {frame.name}"
            for frame in traceback.extract_tb(error.__traceback__)[-_MAX_FRAMES:]
        ],
    }
    code = getattr(error, "sqlstate", None) or getattr(
        getattr(error, "orig", None), "sqlstate", None
    )
    if isinstance(code, str):
        fields["code"] = code
    cause = error.__cause__ or error.__context__
    if cause is not None and depth < _MAX_CAUSES:
        fields["cause"] = _error_fields(cause, depth + 1)
    return fields


def _to_json(event: object, **_kwargs: object) -> str:
    return json.dumps(event, default=str, ensure_ascii=False)


_stdout_lock = threading.Lock()


def _write_stdout(line: str) -> None:
    with _stdout_lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


class _LineLogger:
    """The output end of structlog: one rendered line per call, whatever the level."""

    def __init__(self, write: Callable[[str], None]) -> None:
        self._write = write

    def msg(self, message: str) -> None:
        self._write(message)

    debug = info = warning = error = critical = exception = msg
