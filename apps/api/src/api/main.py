"""Composition root: wires adapters and use cases into the HTTP app, then serves it.

`uv run poe dev` serves `create_app` with auto-reload (scripts/dev.py); `python -m api.main`
serves it once (e2e, production).
"""

import os

import uvicorn
from fastapi import FastAPI

from api.application.category.create_category import CreateCategory
from api.application.category.list_categories import ListCategories
from api.config import load_config
from api.http.app import AppDependencies, build_app
from api.infrastructure.category.sqlalchemy_category_repository import (
    SqlAlchemyCategoryRepository,
)
from api.infrastructure.db.database import create_database, is_database_up
from api.infrastructure.system.logger import create_logger
from api.infrastructure.system.system import system_clock, uuid_generator


def create_app() -> FastAPI:
    config = load_config(os.environ)
    logger = create_logger(level=config.log_level)
    engine = create_database(config.database_url)
    categories = SqlAlchemyCategoryRepository(engine)
    return build_app(
        AppDependencies(
            logger=logger,
            check_database=lambda: is_database_up(engine),
            # Claude-backed or embeddings features add their check here (/llm-feature, /slice).
            optional_checks={},
            create_category=CreateCategory(
                categories=categories, clock=system_clock, ids=uuid_generator
            ),
            list_categories=ListCategories(categories=categories),
            on_shutdown=engine.dispose,
        )
    )


def main() -> None:
    config = load_config(os.environ)
    uvicorn.run(
        create_app(),
        host=config.host,
        port=config.port,
        access_log=False,  # the middleware logs one `request completed` line per request
        log_level="warning",
    )


if __name__ == "__main__":
    main()
