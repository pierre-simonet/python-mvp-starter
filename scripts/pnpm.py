"""pnpm for the poe tasks: `python scripts/pnpm.py <arguments>`.

On Windows pnpm is a .cmd shim that poe (CreateProcess) cannot start by name: it is resolved
through PATH here, as in dev.py and check.py.
"""

import shutil
import subprocess
import sys


def main(argv: list[str]) -> int:
    pnpm = shutil.which("pnpm")
    if pnpm is None:
        print("pnpm not found: install Node 24.2+, then `corepack enable pnpm`.", file=sys.stderr)
        return 127
    return subprocess.run([pnpm, *argv], check=False).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
