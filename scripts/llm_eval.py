"""`uv run poe llm-eval <eval file> <model> [<model>…]`: runs an eval of apps/api/evals/ with
the .env values (ANTHROPIC_API_KEY) in its environment. Evals are billed: run them by hand, with
the developer's yes (`/llm-feature` § 2)."""

import os
import runpy
import sys
from pathlib import Path
from typing import Final

from envfile import environment

EVALS: Final = Path(__file__).resolve().parents[1] / "apps" / "api" / "evals"


def eval_file(argument: str) -> Path | None:
    """The eval to run, or None when the argument is not an eval of apps/api/evals/."""
    path = Path(argument).resolve()
    if not path.is_relative_to(EVALS) or not path.name.endswith("_eval.py"):
        return None
    return path if path.exists() else None


def main(argv: list[str]) -> int:
    path = eval_file(argv[0]) if argv else None
    if path is None:
        print(__doc__, file=sys.stderr)
        return 2
    os.environ.update(environment())
    sys.argv = [str(path), *argv[1:]]
    try:
        runpy.run_path(str(path), run_name="__main__")
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
