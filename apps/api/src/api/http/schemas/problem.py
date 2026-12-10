from api.http.schemas.wire import WireModel


class ProblemDto(WireModel):
    """An HTTP error in the RFC 9457 format (application/problem+json)."""

    type: str
    title: str
    status: int
    detail: str | None = None
    request_id: str | None = None
    """Same value as the `x-request-id` header: finds the matching lines in the API logs."""
