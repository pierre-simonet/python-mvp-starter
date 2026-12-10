"""Dead code and dependencies: `uv run poe deadcode`.

- vulture: functions, classes, methods and imports nothing uses. Its "unused variable" and
  "unused attribute" findings are dropped: on dataclass and Pydantic fields they are noise.
  A name used only by a test still counts as used, like knip in the TS starter.
- deptry: dependencies of apps/api that the code doesn't import, or imports without declaring.
"""

import subprocess
import sys
from typing import Final

SCANNED: Final = ("apps/api/src", "apps/api/tests", "scripts", ".claude/hooks", "tests")
EXCLUDED: Final = ("*/migrations/*",)
# Called by a framework, never by our code.
IGNORED_DECORATORS: Final = (
    "@router.get",
    "@router.post",
    "@router.put",
    "@router.patch",
    "@router.delete",
    "@pytest.fixture",
    "@field_validator",
    "@model_validator",
)
# Overrides a framework calls by name: FastAPI.openapi, urllib's redirect handler.
IGNORED_NAMES: Final = ("test_*", "Test*", "pytest_*", "openapi", "redirect_request")
REPORTED: Final = (
    "unused function",
    "unused class",
    "unused method",
    "unused import",
    "unused property",
    "unreachable code",
)


def vulture_command() -> list[str]:
    return [
        sys.executable,
        "-m",
        "vulture",
        *SCANNED,
        "--min-confidence",
        "60",
        "--exclude",
        ",".join(EXCLUDED),
        "--ignore-decorators",
        ",".join(IGNORED_DECORATORS),
        "--ignore-names",
        ",".join(IGNORED_NAMES),
    ]


def reported_findings(vulture_output: str) -> list[str]:
    return [line for line in vulture_output.splitlines() if any(kind in line for kind in REPORTED)]


def main() -> int:
    vulture = subprocess.run(vulture_command(), capture_output=True, text=True, check=False)
    findings = reported_findings(vulture.stdout)
    for finding in findings:
        print(finding)
    deptry = subprocess.run(
        [sys.executable, "-m", "deptry", ".", "--no-ansi"],
        cwd="apps/api",
        capture_output=True,
        text=True,
        check=False,
    )
    if deptry.returncode != 0:
        print(deptry.stdout + deptry.stderr)
    if findings:
        print(f"{len(findings)} unused item(s): use them, or delete them.")
    return 1 if findings or deptry.returncode != 0 else 0


if __name__ == "__main__":
    sys.exit(main())
