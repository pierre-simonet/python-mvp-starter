"""HTTP application factory. Every dependency is injected: tests drive the app in process
(`TestClient`) with fakes, without a server or a database."""

from collections.abc import AsyncGenerator, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from starlette.exceptions import HTTPException

from api.application.category.create_category import CreateCategory
from api.application.category.list_categories import ListCategories
from api.http.middleware import BodyLimits, RequestContextMiddleware
from api.http.problem import ProblemError, handle_http, handle_problem, handle_validation
from api.http.routes.categories import category_routes
from api.http.routes.client_errors import (
    CLIENT_ERROR_BODY_LIMIT,
    CLIENT_ERRORS_PATH,
    client_error_routes,
)
from api.http.routes.health import HealthCheck, health_routes
from api.infrastructure.system.logger import Log


def _nothing() -> None:
    return None


@dataclass(frozen=True, slots=True, kw_only=True)
class AppDependencies:
    logger: Log
    check_database: HealthCheck
    optional_checks: Mapping[str, HealthCheck]
    """Dependencies the app runs without (a Claude-backed feature…): a failure only degrades."""
    create_category: CreateCategory
    list_categories: ListCategories
    on_shutdown: Callable[[], None] = field(default=_nothing)


def build_app(deps: AppDependencies) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
        yield
        deps.on_shutdown()

    app = _Api(
        title="python-mvp-starter API",
        version="0.1.0",
        # No interactive docs: the contract is contracts/openapi.json (`poe contracts-gen`).
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        separate_input_output_schemas=False,
        lifespan=lifespan,
    )
    app.add_middleware(
        RequestContextMiddleware,
        logger=deps.logger,
        body_limits=BodyLimits(by_path={CLIENT_ERRORS_PATH: CLIENT_ERROR_BODY_LIMIT}),
    )
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.add_exception_handler(HTTPException, handle_http)
    app.add_exception_handler(ProblemError, handle_problem)

    app.include_router(
        health_routes(check_database=deps.check_database, optional_checks=deps.optional_checks)
    )
    app.include_router(
        category_routes(
            create_category=deps.create_category,
            list_categories=deps.list_categories,
            logger=deps.logger,
        )
    )
    app.include_router(client_error_routes(logger=deps.logger))
    return app


class _Api(FastAPI):
    def openapi(self) -> dict[str, Any]:
        """FastAPI's document without its default 422 responses: an invalid request is a 400
        problem here (each route declares it), and 422 means a broken business rule."""
        if self.openapi_schema is None:
            document = get_openapi(
                title=self.title,
                version=self.version,
                routes=self.routes,
                separate_input_output_schemas=self.separate_input_output_schemas,
            )
            for path_item in document.get("paths", {}).values():
                for operation in path_item.values():
                    responses = operation.get("responses", {})
                    if "HTTPValidationError" in str(responses.get("422", "")):
                        del responses["422"]
            schemas = document.get("components", {}).get("schemas", {})
            schemas.pop("HTTPValidationError", None)
            schemas.pop("ValidationError", None)
            self.openapi_schema = document
        return self.openapi_schema
