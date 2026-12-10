from collections.abc import Callable, Mapping

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.application.category.category_repository import CategoryRepository
from api.application.category.create_category import CreateCategory
from api.application.category.list_categories import ListCategories
from api.http.app import AppDependencies, build_app
from api.http.routes.health import HealthCheck
from api.infrastructure.system.logger import Log, silent_logger
from support.fixtures import fixed_clock, sequential_ids
from support.in_memory_category_repository import InMemoryCategoryRepository


def build_test_app(
    *,
    categories: CategoryRepository | None = None,
    database_up: bool = True,
    optional_checks: Mapping[str, HealthCheck] | None = None,
    logger: Log | None = None,
    on_shutdown: Callable[[], None] | None = None,
) -> FastAPI:
    """The full HTTP app wired to fakes. `logger`: a `memory_logger()` to assert on log lines."""
    repository = categories or InMemoryCategoryRepository()
    shutdown = {"on_shutdown": on_shutdown} if on_shutdown is not None else {}
    return build_app(
        AppDependencies(
            logger=logger or silent_logger(),
            check_database=lambda: database_up,
            optional_checks=optional_checks or {},
            create_category=CreateCategory(
                categories=repository, clock=fixed_clock, ids=sequential_ids()
            ),
            list_categories=ListCategories(categories=repository),
            **shutdown,
        )
    )


def client_for(app: FastAPI) -> TestClient:
    """In-process HTTP client: no server, no port."""
    return TestClient(app)
