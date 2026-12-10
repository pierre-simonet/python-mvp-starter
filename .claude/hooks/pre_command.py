"""PreToolUse hook (Bash, PowerShell): blocks a command that breaks a project rule, with what
to do instead (stderr + exit code 2; Claude reads the message and adapts).

Blocked: package installs outside uv and pnpm, tools fetched on the fly (uvx, npx…), reading or
writing .env files, searches that walk the folder holding .env, forced recursive deletes,
git push, destroying the PostgreSQL volume, encoded PowerShell commands.

Tool invocation rules ignore quoted text ("npx" in a commit message is not a command) and the
body of a heredoc written to a file; they do check the payload of `bash -c '…'`, of `$(…)` inside
double quotes, and of a heredoc fed to a shell. A guardrail for habits, backed by
`permissions.deny` in .claude/settings.json.
"""

import re
import sys
from collections.abc import Callable
from typing import Final, Literal, NamedTuple

from hooklib import read_payload, tool_input_string

UV_INSTEAD: Final = (
    "This project uses uv: `uv add <package>` (or `uv add --dev <tool>`), then `uv audit`. "
    "The web app and e2e use pnpm: `pnpm add <package> --filter web`."
)
ENV_INIT: Final = "To create .env from .env.example, run `uv run poe env-init`."

# Every command that prints or sends a file's content. The read-only allowlist in
# .claude/settings.json approves several of them without a prompt (cat, grep, diff, sort, cut,
# curl to 127.0.0.1…): this list keeps .env out of the conversation, so a reader added there is
# added here too.
READERS: Final = (
    r"(?:cat|type|more|less|head|tail|bat|nl|grep|rg|findstr|awk|sed|source|sort|cut|diff"
    r"|uniq|tac|xxd|hexdump|base64|jq|curl|wget|gc|get-content|select-string|sls|copy-item"
    r"|copy|cp|python[\d.]*|py|node)"
)
ENV_FILE: Final = r"(?<![\w.-])\.env(?!\.(?:example|sample|template)\b)(?:\.[\w-]+)?(?![\w.-])"

# Forced recursive deletes, in the Unix, PowerShell and cmd forms. `-Force` alone, `-r` alone or
# `-Filter` are not: those reach the permission prompt instead.
_DELETE: Final = r"(?<![\w-])(?:rm|remove-item|ri|rmdir|rd|del|erase)(?:\.exe)?(?=\s)"
_SEGMENT: Final = r"[^|;&\n]*\s"
_RECURSIVE: Final = r"(?:-[dfiv]*r[dfiv]*|-rec[a-z]*|--recursive)\b"
_FORCE: Final = r"(?:-[driv]*f[driv]*|-fo[a-z]*|--force)\b"


def _cmd_switch(letter: str) -> str:
    """A cmd switch, alone, glued to others (`/f/s/q`) or doubled by Git Bash (`//s`)."""
    return rf"(?:\/\/?[a-z])*\/\/?{letter}\b"


FORCED_RECURSIVE_DELETE: Final = re.compile(
    rf"{_DELETE}(?={_SEGMENT}{_RECURSIVE})(?={_SEGMENT}{_FORCE})"
    rf"|{_DELETE}(?={_SEGMENT}{_cmd_switch('s')})(?={_SEGMENT}{_cmd_switch('q')})",
    re.IGNORECASE,
)

QUOTED: Final = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'")
# `bash -c '…'`, `bash -lc "…"`, `cmd /c "…"`, `powershell -Command "…"`: the payload runs too.
WRAPPER: Final = re.compile(
    r"(?<![\w-])(?:bash|sh|zsh|dash|cmd|pwsh|powershell)(?:\.exe)?\b[^|;&\n]*?\s"
    r"(?:-[a-z]*c|\/\/?c|-command)\s+(\"(?:[^\"\\]|\\.)*\"|'[^']*')",
    re.IGNORECASE,
)
SUBSTITUTION: Final = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
HEREDOC: Final = re.compile(
    r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2[ \t]*(?=\n|$)|\Z)",
    re.DOTALL,
)
INTERPRETER: Final = re.compile(
    r"^(?:bash|sh|zsh|dash|pwsh|powershell|python[\d.]*|py|node|cmd)(?:\.exe)?$", re.IGNORECASE
)
MAX_DEPTH: Final = 2

# --- Searches that never name .env but walk the folder that holds it -------------------------

ROOT_LIKE_PATH: Final = re.compile(
    r"^(?:\.{1,2}(?:[\\/]+\.{1,2})*[\\/]*|\.\*|~.*|[\\/].*|[a-z]:.*|\$.*|%.*)$", re.IGNORECASE
)
ROOT_WILDCARD: Final = re.compile(r"^(?:\.[\\/])?(?:\*|\*\.\*|\.\*)$")
PATTERN_OPTIONS: Final = frozenset({"-e", "-f", "--regexp", "--file"})
GREP_VALUE_LETTERS: Final = "efmABCdD"
RG_VALUE_LETTERS: Final = "efmABCgtTjM"
LONG_VALUE_OPTIONS: Final = frozenset(
    {
        "--regexp",
        "--file",
        "--max-count",
        "--after-context",
        "--before-context",
        "--context",
        "--include",
        "--exclude",
        "--exclude-dir",
        "--exclude-from",
        "--directories",
        "--devices",
        "--binary-files",
        "--label",
        "--glob",
        "--type",
        "--type-not",
        "--threads",
        "--max-columns",
    }
)


def path_operands(args: list[str], value_letters: str) -> list[str]:
    """The path operands of a grep or rg call: what is left once options and pattern go."""
    operands: list[str] = []
    pattern_given = False
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            operands.extend(args[index + 1 :])
            break
        if not arg.startswith("-") or arg == "-":
            operands.append(arg)
            index += 1
            continue
        name = arg.split("=")[0]
        last = "" if arg.startswith("--") else arg[-1]
        pattern_given = pattern_given or name in PATTERN_OPTIONS or last in {"e", "f"}
        takes_next = "=" not in arg and (
            arg in LONG_VALUE_OPTIONS
            or (re.fullmatch(r"-[a-zA-Z]+", arg) is not None and last in value_letters)
        )
        index += 2 if takes_next else 1
    return operands if pattern_given else operands[1:]


def _reaches_root(operands: list[str]) -> bool:
    return not operands or any(ROOT_LIKE_PATH.match(operand) for operand in operands)


def _grep_walks_root(args: list[str]) -> bool:
    recursive = any(
        re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*", arg)
        or re.fullmatch(r"--(?:dereference-)?recursive|--directories=recurse", arg)
        or (arg == "-d" and index + 1 < len(args) and args[index + 1] == "recurse")
        for index, arg in enumerate(args)
    )
    return recursive and _reaches_root(path_operands(args, GREP_VALUE_LETTERS))


def _rg_walks_root(args: list[str]) -> bool:
    """rg skips ignored and hidden files, so .env only with both turned off."""
    everything = any(re.match(r"-[a-zA-Z]*u[a-zA-Z]*u", arg) for arg in args)
    no_ignore = any(re.fullmatch(r"--no-ignore(?:-vcs)?|-[a-zA-Z]*u[a-zA-Z]*", arg) for arg in args)
    hidden = any(arg in {"--hidden", "-."} for arg in args)
    return (everything or (no_ignore and hidden)) and _reaches_root(
        path_operands(args, RG_VALUE_LETTERS)
    )


def _git_grep_walks_root(args: list[str]) -> bool:
    """`git grep` searches tracked files only, unless told to search the rest."""
    return "grep" in args and (
        "--no-exclude-standard" in args
        or ("--no-index" in args and "--exclude-standard" not in args)
    )


def _segment_walks_root(segment: str) -> bool:  # noqa: PLR0911
    words = segment.split()
    if not words:
        return False
    command, args = words[0], words[1:]
    if re.fullmatch(r"(?:e|f)?grep(?:\.exe)?", command, re.IGNORECASE):
        return _grep_walks_root(args)
    if re.fullmatch(r"rg(?:\.exe)?", command, re.IGNORECASE):
        return _rg_walks_root(args)
    if re.fullmatch(r"git(?:\.exe)?", command, re.IGNORECASE):
        return _git_grep_walks_root(args)
    if re.fullmatch(r"select-string|sls", command, re.IGNORECASE):
        return any(ROOT_WILDCARD.match(path) for arg in args for path in arg.split(","))
    if re.fullmatch(r"findstr(?:\.exe)?", command, re.IGNORECASE):
        return any(re.fullmatch(r"[/-][a-z]*s[a-z]*", arg, re.IGNORECASE) for arg in args) and any(
            ROOT_WILDCARD.match(arg) for arg in args
        )
    return False


RECURSIVE_LISTING_INTO_READER: Final = re.compile(
    r"(?<![\w-])(?:get-childitem|gci|dir|ls)\b([^|;&\n]*)\|\s*"
    r"(?:select-string|sls|get-content|gc|cat|type)\b",
    re.IGNORECASE,
)


def _listing_reads_root(command: str) -> bool:
    """`Get-ChildItem -Recurse | Select-String …`: every file found is read, .env included."""
    for match in RECURSIVE_LISTING_INTO_READER.finditer(command):
        listing = match.group(1)
        recursive = re.search(r"\s-r(?:e(?:c(?:u(?:r(?:se?)?)?)?)?)?\b", listing, re.IGNORECASE)
        narrowed = re.search(r"\s-(?:filter|fi|include|inc)\b", listing, re.IGNORECASE) and not (
            re.search("env", listing, re.IGNORECASE)
        )
        if recursive and not narrowed:
            return True
    return False


def walks_env_folder(command: str) -> bool:
    segments = re.split(r"[|;&\n]", command)
    return any(_segment_walks_root(segment) for segment in segments) or _listing_reads_root(command)


# --- Rules -----------------------------------------------------------------------------------


class Rule(NamedTuple):
    """Immutable, without `dataclasses` (it imports `inspect`: ~50 ms on every command)."""

    pattern: re.Pattern[str] | Callable[[str], bool]
    message: str
    scope: Literal["raw", "unquoted"] = "unquoted"

    def broken_by(self, raw: str, unquoted: str) -> bool:
        text = raw if self.scope == "raw" else unquoted
        if isinstance(self.pattern, re.Pattern):
            return self.pattern.search(text) is not None
        return self.pattern(text)


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


RULES: Final = (
    Rule(
        _rx(
            r"(?<![\w-])(?:pip[\d.]*(?:\.exe)?|(?:python[\d.]*|py)(?:\.exe)?\s+-m\s+pip"
            r"|uv(?:\.exe)?\s+pip)\s+(?:install|uninstall|sync|download)\b"
        ),
        UV_INSTEAD,
    ),
    Rule(
        _rx(
            r"(?<![\w-])(?:poetry|conda|mamba|micromamba|pipenv|pdm)(?:\.exe)?\s+"
            r"(?:add|install|create|remove|update|sync)\b"
        ),
        UV_INSTEAD,
    ),
    Rule(
        _rx(
            r"(?<![\w/-])(?:uvx|pipx)(?:\.exe)?\b|(?<![\w-])uv(?:\.exe)?\s+tool\s+(?:run|install)\b"
        ),
        "uvx, pipx and `uv tool` fetch and run a package outside the project. Add the tool as a "
        "dev dependency (`uv add --dev <tool>`), then run it with `uv run <tool>`.",
    ),
    Rule(
        _rx(r"(?<![\w-])npm(?:\.cmd)?\s+(?:install|i|add|ci|uninstall|update)\b"),
        "The web app and e2e use pnpm: `pnpm add <package> --filter web`, or `pnpm install`.",
    ),
    Rule(_rx(r"(?<![\w-])yarn(?:\.cmd)?\b"), "The web app and e2e use pnpm, not yarn."),
    Rule(
        _rx(r"(?<![\w/-])(?:npx|pnpx)(?:\.cmd)?\b|(?<![\w-])pnpm(?:\.cmd)?\s+dlx\b"),
        "npx and pnpm dlx install an arbitrary package on the fly. Add the tool as a "
        "devDependency (`pnpm add -D <package>`), then run it with `pnpm exec <tool>`.",
    ),
    Rule(
        _rx(r"(?<![\w-])pnpm(?:\.cmd)?\s+(?:add|install|i)\b[^|;&\n]*\s(?:-g|--global)\b"),
        "No global installs: add the dependency to the project.",
    ),
    Rule(
        _rx(rf"\b{READERS}\b[^|;&\n]*?{ENV_FILE}"),
        f"Reading .env files is forbidden: secrets must not enter the conversation. {ENV_INIT}",
        scope="raw",
    ),
    Rule(
        _rx(
            r"(?:>{1,2}|\btee\b(?:\s+-a)?|\b(?:set-content|add-content|out-file|sc|ac"
            r"|mv|move|move-item|ren|rename-item)\b[^|;&\n]*?)\s*[\"']?" + ENV_FILE
        ),
        f"Writing .env from a command is forbidden: the developer fills it in. {ENV_INIT}",
        scope="raw",
    ),
    Rule(
        walks_env_folder,
        "This search walks the folder that holds .env without excluding it, so it would print "
        "the secrets. Search the tracked files with `git grep <pattern>`, or name the folders: "
        "`grep -rn <pattern> apps scripts`.",
    ),
    Rule(
        _rx(
            r"\bdocker(?:\.exe)?(?:\s+compose|-compose)\b[^|;&\n]*\sconfig\b[^|;&\n]*\s--environment\b"
        ),
        "`docker compose config --environment` prints the values read from .env: secrets must "
        "not enter the conversation. `docker compose config` alone shows the resolved file.",
    ),
    Rule(
        _rx(r"(?<![\w-])(?:pwsh|powershell)(?:\.exe)?\b[^|;&\n]*\s-(?:e|ec|en\w*)\b"),
        "An encoded PowerShell command can't be reviewed: write the command in plain text.",
    ),
    Rule(
        FORCED_RECURSIVE_DELETE,
        "Forced recursive deletes (rm -rf, Remove-Item -Recurse -Force, rd /s /q) are forbidden: "
        "delete files one by one, or ask first.",
    ),
    Rule(
        _rx(r"(?<![\w-])git(?:\.exe)?(?:\s+(?:-[Cc]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+push\b"),
        "No push: you commit in Conventional Commits, the developer pushes.",
    ),
    Rule(
        _rx(
            r"\bdocker(?:\.exe)?(?:(?:\s+compose|-compose)\b[^|;&\n]*\sdown\b[^|;&\n]*\s"
            r"(?:-v|--volumes)\b|\s+volume\s+(?:rm|remove|prune)\b|\s+system\s+prune\b)"
        ),
        "This command destroys the PostgreSQL data (Docker volume). Use `uv run poe db-down` to "
        "stop the database, or ask the developer first.",
    ),
)


def _consumer(command: str, start: int) -> str:
    """The first word of the command that a heredoc starting at `start` feeds."""
    line_start = command.rfind("\n", 0, start) + 1
    segment = re.split(r"[|;&(]", command[line_start:start])[-1]
    words = segment.split()
    return words[0] if words else ""


def split_heredocs(command: str) -> tuple[str, list[str]]:
    """(command without heredoc bodies, bodies that run because a shell or interpreter reads
    them). A body written to a file (`cat <<EOF > notes.md`) is text, not a command."""
    executed: list[str] = []

    def replace(match: re.Match[str]) -> str:
        rest_of_line = match.group(3)
        piped_to = re.search(r"\|\s*(\S+)", rest_of_line)
        consumer = _consumer(command, match.start())
        if INTERPRETER.match(consumer) or (piped_to and INTERPRETER.match(piped_to.group(1))):
            executed.append(match.group(4))
        return f"<<{match.group(2)}{rest_of_line}\n"

    return HEREDOC.sub(replace, command), executed


def without_quoted_text(command: str) -> str:
    return QUOTED.sub('""', command)


def embedded_commands(command: str) -> list[str]:
    """What runs inside the command's text: shell wrapper payloads outside quotes, and command
    substitutions inside double quotes (`echo "$(npx …)"` runs npx)."""
    quoted_spans = [match.span() for match in QUOTED.finditer(command)]
    payloads = [
        match.group(1)[1:-1]
        for match in WRAPPER.finditer(command)
        if not any(start <= match.start() < end for start, end in quoted_spans)
    ]
    for match in QUOTED.finditer(command):
        if match.group(0).startswith('"'):
            payloads.extend(
                found.group(1) if found.group(1) is not None else found.group(2)
                for found in SUBSTITUTION.finditer(match.group(0))
            )
    return payloads


def broken_rule(command: str, depth: int = 0) -> Rule | None:
    """The first rule the command breaks, or None."""
    text, executed = split_heredocs(command)
    unquoted = without_quoted_text(text)
    for rule in RULES:
        if rule.broken_by(text, unquoted):
            return rule
    if depth >= MAX_DEPTH:
        return None
    for payload in [*executed, *embedded_commands(text)]:
        broken = broken_rule(payload, depth + 1)
        if broken is not None:
            return broken
    return None


def main() -> int:
    command = tool_input_string(read_payload(), "command")
    if command is None:
        return 0
    broken = broken_rule(command)
    if broken is None:
        return 0
    sys.stderr.write(broken.message + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
