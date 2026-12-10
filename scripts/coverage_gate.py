"""Python tests with coverage, checked file by file: `uv run poe test-cov` (and `poe check`).

coverage.py only knows a global `fail_under`. A file under-tested in a well-tested codebase
would pass it, so this gate reads the JSON report and checks every file of the `api` package:

- domain, application and wire schemas (the core and the contract): 80% of statements,
  branches and functions;
- every other file: at least 60% of statements and functions.

A file that no test imports shows 0% (coverage reports every file of the package): it fails.
"""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

REPORT: Final = Path("coverage.json")
CORE_PREFIXES: Final = (
    "apps/api/src/api/domain/",
    "apps/api/src/api/application/",
    "apps/api/src/api/http/schemas/",
)
CORE_MINIMUM: Final = 80.0
FLOOR_MINIMUM: Final = 60.0


@dataclass(frozen=True, slots=True)
class FileCoverage:
    path: str
    statements: float
    branches: float | None
    functions: float | None


def file_coverages(report: dict[str, Any]) -> list[FileCoverage]:
    files = report.get("files", {})
    if not isinstance(files, dict):
        return []
    return [_file_coverage(path.replace("\\", "/"), data) for path, data in files.items()]


def _file_coverage(path: str, data: dict[str, Any]) -> FileCoverage:
    summary: dict[str, Any] = data.get("summary", {})
    branches = summary.get("num_branches", 0)
    functions = data.get("functions", {})
    named = (
        [value for name, value in functions.items() if name] if isinstance(functions, dict) else []
    )
    with_code = [entry["summary"] for entry in named if entry["summary"]["num_statements"] > 0]
    return FileCoverage(
        path=path,
        statements=float(summary.get("percent_statements_covered", 100.0)),
        branches=float(summary["percent_branches_covered"]) if branches else None,
        functions=(
            100.0 * sum(1 for entry in with_code if entry["covered_lines"] > 0) / len(with_code)
            if with_code
            else None
        ),
    )


def violations(coverages: list[FileCoverage]) -> list[str]:
    found: list[str] = []
    for coverage in coverages:
        core = coverage.path.startswith(CORE_PREFIXES)
        minimum = CORE_MINIMUM if core else FLOOR_MINIMUM
        metrics = {"statements": coverage.statements, "functions": coverage.functions}
        if core:
            metrics["branches"] = coverage.branches
        found.extend(
            f"{coverage.path}: {metric} {value:.0f}% < {minimum:.0f}%"
            for metric, value in metrics.items()
            if value is not None and value < minimum
        )
    return found


def main(argv: list[str]) -> int:
    tests = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--cov",
            f"--cov-report=json:{REPORT}",
            "--cov-report=",
            *argv,
        ],
        check=False,
    )
    if tests.returncode != 0:
        return tests.returncode
    found = violations(file_coverages(json.loads(REPORT.read_text(encoding="utf-8"))))
    for violation in found:
        print(f"Coverage too low: {violation}")
    if found:
        print("Test the uncovered branches, or delete the code nothing needs.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
