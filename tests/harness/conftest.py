from pathlib import Path

import pytest
from hookrunner import git


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """An empty project folder: hooks write their state under it, never under the repo."""
    return tmp_path


@pytest.fixture
def repo(project: Path) -> Path:
    """A git project with one commit, ignoring the hook state as the starter's `.gitignore`
    does: otherwise the state files show up in `git status`."""
    git(project, "init", "-q")
    (project / ".gitignore").write_text(".claude/state/\n", encoding="utf-8")
    git(project, "add", ".gitignore")
    git(project, "commit", "-q", "-m", "init")
    return project
