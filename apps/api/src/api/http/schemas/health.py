from typing import Literal

from api.http.schemas.wire import WireModel

type DependencyStatus = Literal["up", "down"]


class HealthDto(WireModel):
    status: Literal["ok", "degraded"]
    """`degraded` when any dependency is down; only a database outage turns it into a 503."""
    database: DependencyStatus
    optional: dict[str, DependencyStatus]
    """Dependencies the app can run without (a Claude-backed feature…), by name."""
