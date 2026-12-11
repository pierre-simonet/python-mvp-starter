"""Every check, in parallel: `uv run poe check`.

The Stop hook (.claude/hooks/stop_check.py) runs the same checks, limited to the kinds of files
the session changed, so a docs-only turn costs nothing and a Python-only turn skips the web.
A full run (no --scope, no --only) that is green leaves .claude/state/last-green.json, the HEAD
and `git status` it checked: the Stop hook skips while the tree is still that one. A full run
that is red deletes it. The Stop hook always passes --scope, so its own runs never write it.

    uv run poe check                    # everything
    uv run python scripts/check.py --scope py
    uv run python scripts/check.py --only pytest,ty
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude" / "hooks"))

from stop_check import forget_green, git_head, git_status_snapshot, record_green

ROOT: Final = Path(__file__).resolve().parents[1]

type Scope = Literal["py", "contracts", "web"]
SCOPES: Final[tuple[Scope, ...]] = ("py", "contracts", "web")
OUTPUT_LIMIT: Final = 1500


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    scope: Scope
    command: tuple[str, ...]
    # Where the useful part of a failure is: vitest and pytest summarize at the end.
    keep: Literal["head", "tail"] = "head"
    timeout: float = 240.0


@dataclass(frozen=True, slots=True)
class Outcome:
    check: Check
    passed: bool
    output: str
    seconds: float


def venv_tool(name: str) -> str:
    """A console script of the project's virtual environment (ty.exe on Windows)."""
    found = shutil.which(name, path=str(Path(sys.executable).parent))
    return found or name


def web_ready(root: Path = ROOT) -> bool:
    return (root / "apps" / "web" / "package.json").exists() and (root / "node_modules").exists()


def all_checks(*, with_web: bool) -> tuple[Check, ...]:
    python = sys.executable
    checks = [
        Check("ruff", "py", (python, "-m", "ruff", "check", ".", "--output-format", "concise")),
        Check("ruff format", "py", (python, "-m", "ruff", "format", "--check", ".")),
        Check("ty", "py", (venv_tool("ty"), "check", "--output-format", "concise")),
        Check("import-linter", "py", (venv_tool("lint-imports"), "--no-cache")),
        Check("deadcode", "py", (python, "scripts/deadcode.py")),
        Check("pytest", "py", (python, "scripts/coverage_gate.py"), keep="tail"),
        Check("contracts", "contracts", (python, "scripts/contracts_gen.py", "--check")),
    ]
    if with_web:
        pnpm = shutil.which("pnpm") or "pnpm"
        checks += [
            Check("tsc", "web", (pnpm, "--filter", "web", "exec", "tsc", "--noEmit")),
            Check("biome", "web", (pnpm, "exec", "biome", "check", ".", "--colors=off")),
            Check(
                "vitest",
                "web",
                (pnpm, "--filter", "web", "exec", "vitest", "run", "--coverage"),
                keep="tail",
            ),
            Check("knip", "web", (pnpm, "exec", "knip", "--no-progress")),
        ]
    return tuple(checks)


def select(
    checks: Iterable[Check], scopes: Iterable[Scope], only: Iterable[str] = ()
) -> tuple[Check, ...]:
    wanted_scopes = set(scopes)
    wanted_names = set(only)
    return tuple(
        check
        for check in checks
        if check.scope in wanted_scopes and (not wanted_names or check.name in wanted_names)
    )


def run_check(check: Check, cwd: Path = ROOT) -> Outcome:
    started = time.perf_counter()
    try:
        result = subprocess.run(
            check.command,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=check.timeout,
            env=_quiet_env(),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return Outcome(
            check,
            passed=False,
            output=f"timed out after {check.timeout:.0f} s",
            seconds=check.timeout,
        )
    except OSError as error:
        return Outcome(check, passed=False, output=f"could not start: {error}", seconds=0.0)
    output = (result.stdout + result.stderr).strip()
    return Outcome(check, result.returncode == 0, output, time.perf_counter() - started)


def run_all(
    checks: Sequence[Check], runner: Callable[[Check], Outcome] = run_check
) -> tuple[Outcome, ...]:
    if not checks:
        return ()
    with ThreadPoolExecutor(max_workers=len(checks)) as executor:
        return tuple(executor.map(runner, checks))


def excerpt(outcome: Outcome, limit: int = OUTPUT_LIMIT) -> str:
    text = outcome.output
    if len(text) <= limit:
        return text
    if outcome.check.keep == "tail":
        return "[…truncated]\n" + text[-limit:]
    return text[:limit] + "\n[…truncated]"


def failure_report(outcomes: Iterable[Outcome]) -> str:
    return "\n\n".join(
        f"## {outcome.check.name}\n{excerpt(outcome)}" for outcome in outcomes if not outcome.passed
    )


def _quiet_env() -> dict[str, str]:
    return {**os.environ, "NO_COLOR": "1", "FORCE_COLOR": "0", "CI": "1", "PYTHONUTF8": "1"}


def main(
    argv: Sequence[str], *, runner: Callable[[Check], Outcome] = run_check, root: Path = ROOT
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scope", default=None, help="py,contracts,web (default: all)")
    parser.add_argument("--only", default="", help="check names, comma-separated")
    args = parser.parse_args(argv)
    wanted = SCOPES if args.scope is None else tuple(args.scope.split(","))
    scopes = [scope for scope in SCOPES if scope in wanted]
    only = [name.strip() for name in args.only.split(",") if name.strip()]
    # Decided from the flags, not from the scopes: the Stop hook passes all three at times.
    full = args.scope is None and not only
    head, snapshot = (git_head(root), git_status_snapshot(root)) if full else (None, {})
    checks = select(all_checks(with_web=web_ready(root)), scopes, only)
    outcomes = run_all(checks, runner)
    for outcome in outcomes:
        mark = "ok  " if outcome.passed else "FAIL"
        print(f"{mark} {outcome.check.name:<14} {outcome.seconds:5.1f} s", flush=True)
    report = failure_report(outcomes)
    if full and report:
        forget_green(root)
    elif full:
        record_green(root, head=head, snapshot=snapshot)
    if report:
        print("\n" + report)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
