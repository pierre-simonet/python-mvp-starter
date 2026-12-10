from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import Final

from fastapi import APIRouter, Response

from api.http.schemas.health import DependencyStatus, HealthDto

type HealthCheck = Callable[[], bool]
"""True when the dependency answers. Names are set in code, never taken from a request."""

CHECK_TIMEOUT_SECONDS: Final = 2.0
_DATABASE: Final = "database"


def health_routes(
    *, check_database: HealthCheck, optional_checks: Mapping[str, HealthCheck]
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/health", responses={503: {"model": HealthDto}})
    def health(response: Response) -> HealthDto:
        results = run_checks({_DATABASE: check_database, **optional_checks})
        database_up = results.pop(_DATABASE)
        response.status_code = 200 if database_up else 503
        return HealthDto(
            status="ok" if database_up and all(results.values()) else "degraded",
            database=_status(database_up),
            optional={name: _status(up) for name, up in results.items()},
        )

    return router


def run_checks(checks: Mapping[str, HealthCheck]) -> dict[str, bool]:
    """Runs every check in parallel. One that raises or hangs past the timeout counts as down:
    the health route itself never fails."""
    executor = ThreadPoolExecutor(max_workers=max(1, len(checks)))
    futures: dict[str, Future[bool]] = {
        name: executor.submit(_safely, check) for name, check in checks.items()
    }
    done, _ = wait(futures.values(), timeout=CHECK_TIMEOUT_SECONDS)
    # A hung check keeps its thread; the answer doesn't wait for it.
    executor.shutdown(wait=False, cancel_futures=True)
    return {name: future in done and future.result() for name, future in futures.items()}


def _safely(check: HealthCheck) -> bool:
    try:
        return check() is True
    except Exception:  # noqa: BLE001 - any failure of a dependency check means "down"
        return False


def _status(up: bool) -> DependencyStatus:  # noqa: FBT001
    return "up" if up else "down"
