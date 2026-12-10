"""Base classes of the wire format: the published language between the API and the web app.

The domain has its own model; these classes are only the shape on the wire (camelCase JSON).
`uv run poe contracts-gen` turns them into contracts/openapi.json, then into the zod schemas
the web app validates every response with.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class WireModel(BaseModel):
    """A response body: camelCase on the wire, immutable."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
        frozen=True,
    )


class StrictRequest(WireModel):
    """A request body: an unknown field is rejected with a 400 (mass assignment)."""

    model_config = ConfigDict(extra="forbid")
