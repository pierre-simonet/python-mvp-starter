from typing import Annotated, Final, Literal

from pydantic import StringConstraints

from api.http.schemas.wire import StrictRequest

CLIENT_ERROR_MESSAGE_MAX_LENGTH: Final = 1000
CLIENT_ERROR_PATH_MAX_LENGTH: Final = 300
CLIENT_ERROR_STACK_MAX_LENGTH: Final = 5000


class ClientErrorReport(StrictRequest):
    """An error the browser reports (POST /api/client-errors), so it lands in the API logs."""

    source: Literal["render", "query", "mutation", "unhandled"]
    message: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=CLIENT_ERROR_MESSAGE_MAX_LENGTH
        ),
    ]
    path: Annotated[
        str, StringConstraints(max_length=CLIENT_ERROR_PATH_MAX_LENGTH, pattern=r"^/[^?#]*$")
    ]
    """The page where it happened (`location.pathname`): no query string, no fragment."""
    stack: Annotated[str, StringConstraints(max_length=CLIENT_ERROR_STACK_MAX_LENGTH)] | None = None
