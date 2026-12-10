"""Rules import-linter can't express: run with the other tests."""

import ast
import re
from pathlib import Path

import pytest

API_SRC = Path(__file__).resolve().parents[2] / "src" / "api"
REPO = Path(__file__).resolve().parents[4]

# The domain is pure: these standard modules only, and other domain modules.
DOMAIN_ALLOWED_IMPORTS = frozenset(
    {
        "__future__",
        "abc",
        "collections",
        "dataclasses",
        "datetime",
        "decimal",
        "enum",
        "functools",
        "itertools",
        "math",
        "operator",
        "re",
        "typing",
        "uuid",
    }
)


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
    return modules


@pytest.mark.parametrize(
    "path", sorted((API_SRC / "domain").rglob("*.py")), ids=lambda path: path.name
)
def test_the_domain_imports_only_allowlisted_standard_modules(path: Path) -> None:
    outside = {
        module
        for module in imported_modules(path)
        if not module.startswith("api.domain")
        and module.split(".")[0] not in DOMAIN_ALLOWED_IMPORTS
    }

    assert outside == set(), f"{path.name} imports {sorted(outside)}"


SKIPPING = re.compile(r"pytest\.(?:skip|xfail)\b|mark\.(?:skip|skipif|xfail)\b|importorskip")
TEST_ROOTS = (REPO / "apps" / "api" / "tests", REPO / "tests")


def test_no_test_is_skipped_or_expected_to_fail() -> None:
    """A test that cannot pass yet is not committed: skips hide regressions."""
    offenders = [
        f"{path.relative_to(REPO)}:{number}"
        for root in TEST_ROOTS
        for path in root.rglob("*.py")
        if path != Path(__file__).resolve()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if SKIPPING.search(line)
    ]

    assert offenders == []
