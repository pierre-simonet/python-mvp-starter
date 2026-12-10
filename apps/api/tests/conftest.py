"""Every test under tests/integration/ is marked `integration`: `uv run poe test-unit` skips
them (no PostgreSQL needed)."""

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)
