from pathlib import Path

import pytest


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """An empty project folder: hooks write their state under it, never under the repo."""
    return tmp_path
