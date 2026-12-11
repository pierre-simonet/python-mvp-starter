import json
import subprocess
import time
from pathlib import Path

import check as check_script
import pytest
from hooklib import SessionState, head, load_state, prune_states, read_payload, save_state, tail
from hookrunner import REPO, git, run_hook
from post_edit import biome_command, classify, ruff_commands
from preflight import Check
from session_start import full_context, remember_starting_point, short_context
from stop_check import (
    changed_since,
    decide,
    git_head,
    git_status_snapshot,
    green_marker_matches,
    green_marker_path,
    kinds_of,
    load_green_marker,
    record_green,
    scopes_for,
)


class TestHooklib:
    def test_reads_a_payload_and_survives_garbage(self) -> None:
        assert read_payload('{"session_id": "s"}') == {"session_id": "s"}
        assert read_payload("not json") == {}
        assert read_payload("[1, 2]") == {}

    def test_keeps_the_state_of_a_session(self, project: Path) -> None:
        save_state(project, "a/b", SessionState(dirty=["py"], blocks=2, snapshot={"x.py": 1.0}))

        state = load_state(project, "a/b")

        assert (state.dirty, state.blocks, state.snapshot) == (["py"], 2, {"x.py": 1.0})
        assert load_state(project, "other").blocks == 0

    def test_prunes_the_states_older_than_a_week(self, project: Path) -> None:
        save_state(project, "old", SessionState())
        save_state(project, "new", SessionState())

        deleted = prune_states(project, now=time.time() + 8 * 24 * 3600)

        assert deleted == 2

    def test_truncates_long_output_on_the_useful_side(self) -> None:
        assert head("abcdef", 3).startswith("abc")
        assert tail("abcdef", 3).endswith("def")
        assert head("abc", 3) == "abc"


@pytest.mark.parametrize(
    ("path", "kinds"),
    [
        ("apps/api/src/api/domain/category/category.py", {"py", "contracts"}),
        ("apps/api/tests/domain/test_category.py", {"py"}),
        ("scripts/check.py", {"py"}),
        (".claude/hooks/stop_check.py", {"py"}),
        ("pyproject.toml", {"py"}),
        ("apps/web/src/app.tsx", {"web"}),
        ("e2e/categories.spec.ts", {"web"}),
        ("package.json", {"web"}),
        ("contracts/openapi.json", {"contracts"}),
        ("README.md", set()),
        (".claude/skills/slice/SKILL.md", set()),
    ],
)
def test_classifies_a_changed_file(path: str, kinds: set[str]) -> None:
    assert classify(path) == kinds


def test_formats_python_without_touching_unused_imports() -> None:
    check, format_ = ruff_commands(Path("ruff"), Path("x.py"))

    assert check[:3] == ["ruff", "check", "--fix"]
    assert "F401,F841" in check
    assert format_ == ["ruff", "format", "x.py"]


def test_formats_web_files_without_the_lint_scan(project: Path) -> None:
    package = project / "node_modules" / "@biomejs" / "biome" / "package.json"
    package.parent.mkdir(parents=True)
    package.write_text(json.dumps({"bin": {"biome": "bin/biome"}}), encoding="utf-8")

    command = biome_command(project, Path("x.ts"))

    assert command is not None
    assert command[2:4] == ["format", "--write"]
    assert "check" not in command


class TestStopCheck:
    def test_sees_files_changed_created_and_deleted_since_the_last_green_run(self) -> None:
        snapshot = {"a.py": 1.0, "gone.py": 1.0, "same.py": 1.0}
        current = {"a.py": 2.0, "new.py": 1.0, "same.py": 1.0}

        assert changed_since(snapshot, current) == {"a.py", "new.py", "gone.py"}

    def test_runs_only_the_toolchains_the_changes_need(self) -> None:
        assert scopes_for(kinds_of({"apps/api/src/api/main.py"})) == ["contracts", "py"]
        assert scopes_for(kinds_of({"apps/web/src/app.tsx"})) == ["web"]
        assert scopes_for(kinds_of({"README.md"})) == []

    def test_skips_when_nothing_changed(self) -> None:
        assert decide(SessionState(), stop_hook_active=False, kinds=set()) == "skip"

    def test_checks_up_to_three_times_then_releases(self) -> None:
        assert decide(SessionState(blocks=2), stop_hook_active=True, kinds={"py"}) == "check"
        assert decide(SessionState(blocks=3), stop_hook_active=True, kinds={"py"}) == "release"

    def test_a_new_turn_is_checked_whatever_the_count(self) -> None:
        assert decide(SessionState(blocks=3), stop_hook_active=False, kinds={"py"}) == "check"

    def test_skips_when_the_last_full_check_was_green_on_this_tree(self) -> None:
        state = SessionState(dirty=["py"], blocks=1)

        assert decide(state, stop_hook_active=True, kinds={"py"}, tree_green=True) == "green"


class TestGreenMarker:
    def test_matches_the_tree_the_last_full_check_saw(self) -> None:
        marker = {"head": "abc", "snapshot": {"a.py": 1.0}}

        assert green_marker_matches(marker, head="abc", snapshot={"a.py": 1.0})

    @pytest.mark.parametrize(
        ("marker", "head", "snapshot"),
        [
            pytest.param(
                {"head": "abc", "snapshot": {"a.py": 1.0}}, "abc", {"a.py": 2.0}, id="edit"
            ),
            pytest.param({"head": "abc", "snapshot": {}}, "abc", {"new.py": 1.0}, id="new file"),
            pytest.param({"head": "abc", "snapshot": {}}, "def", {}, id="new commit"),
            pytest.param({"head": "abc", "snapshot": {}}, None, {}, id="no head"),
            pytest.param(None, "abc", {}, id="no marker"),
            pytest.param(["abc"], "abc", {}, id="malformed marker"),
        ],
    )
    def test_does_not_match_another_tree(
        self, marker: object, head: str | None, snapshot: dict[str, float]
    ) -> None:
        assert not green_marker_matches(marker, head=head, snapshot=snapshot)


def _passed(item: check_script.Check) -> check_script.Outcome:
    return check_script.Outcome(item, passed=True, output="", seconds=0.0)


def _failed(item: check_script.Check) -> check_script.Outcome:
    return check_script.Outcome(item, passed=False, output="red", seconds=0.0)


class TestFullCheckMarker:
    def test_a_full_green_run_records_the_tree_it_checked(self, repo: Path) -> None:
        code = check_script.main([], runner=_passed, root=repo)

        assert code == 0
        assert load_green_marker(repo) == {"head": git_head(repo), "snapshot": {}}

    @pytest.mark.parametrize(
        "argv", [["--scope", "py"], ["--scope", "contracts,py,web"], ["--only", "ruff"]]
    )
    def test_a_scoped_run_records_nothing(self, repo: Path, argv: list[str]) -> None:
        check_script.main(argv, runner=_passed, root=repo)

        assert not green_marker_path(repo).exists()

    def test_a_full_red_run_forgets_the_last_green_tree(self, repo: Path) -> None:
        check_script.main([], runner=_passed, root=repo)

        code = check_script.main([], runner=_failed, root=repo)

        assert code == 1
        assert not green_marker_path(repo).exists()


class TestStopAfterAGreenFullCheck:
    def test_skips_and_clears_the_session_state(self, repo: Path) -> None:
        save_state(repo, "g1", SessionState(dirty=["py", "web"], blocks=2))
        record_green(repo, head=git_head(repo), snapshot=git_status_snapshot(repo))

        result = run_hook("stop_check.py", json.dumps({"session_id": "g1"}), repo)

        assert (result.returncode, result.stdout) == (0, "")
        assert (load_state(repo, "g1").dirty, load_state(repo, "g1").blocks) == ([], 0)

    def test_checks_again_after_a_file_change(self, repo: Path) -> None:
        save_state(repo, "g2", SessionState(dirty=["py"]))
        record_green(repo, head=git_head(repo), snapshot=git_status_snapshot(repo))
        (repo / "new.py").write_text("x = 1\n", encoding="utf-8")

        result = run_hook("stop_check.py", json.dumps({"session_id": "g2"}), repo)

        assert json.loads(result.stdout)["decision"] == "block"  # no .venv here: "run uv sync"

    def test_checks_again_after_a_new_commit(self, repo: Path) -> None:
        save_state(repo, "g3", SessionState(dirty=["py"]))
        record_green(repo, head=git_head(repo), snapshot=git_status_snapshot(repo))
        git(repo, "commit", "-q", "--allow-empty", "-m", "next")

        result = run_hook("stop_check.py", json.dumps({"session_id": "g3"}), repo)

        assert json.loads(result.stdout)["decision"] == "block"


class TestSessionStart:
    def test_full_context_tells_whether_to_fix_the_environment_first(self) -> None:
        red = [Check("Docker", "fail", "engine unreachable")]

        assert full_context(red).startswith("Environment incomplete (1 red item(s))")
        assert full_context([Check("Python", "ok", "3.14")]).startswith("Environment ready")

    def test_short_context_lists_what_is_not_green_and_the_last_commits(self) -> None:
        checks = [Check("Python", "ok", "3.14"), Check("Ports", "warn", "3000 in use")]

        context = short_context(checks, "abc123 feat(api): add tag domain", "init/starter")

        assert "Ports" in context
        assert "Python" not in context
        assert "abc123 feat(api): add tag domain" in context


class TestHooksAsClaudeRunsThem:
    def test_the_command_hook_blocks_with_exit_code_2_and_a_message(self, project: Path) -> None:
        payload = json.dumps({"tool_input": {"command": "git push"}})

        result = run_hook("pre_command.py", payload, project)

        assert result.returncode == 2
        assert "No push" in result.stderr

    def test_the_command_hook_lets_a_normal_command_through(self, project: Path) -> None:
        result = run_hook("pre_command.py", json.dumps({"tool_input": {"command": "ls"}}), project)

        assert (result.returncode, result.stderr) == (0, "")

    def test_the_edit_hook_records_the_kind_of_change(self, project: Path) -> None:
        file = project / "README.md"
        file.write_text("x", encoding="utf-8")
        payload = {"session_id": "s1", "tool_input": {"file_path": str(file)}}

        result = run_hook("post_edit.py", json.dumps(payload), project)

        assert result.returncode == 0
        assert load_state(project, "s1").dirty == []

    def test_the_stop_hook_does_nothing_when_no_code_changed(self, project: Path) -> None:
        payload = json.dumps({"session_id": "s2", "stop_hook_active": False})

        result = run_hook("stop_check.py", payload, project)

        assert (result.returncode, result.stdout) == (0, "")

    def test_the_stop_hook_blocks_when_the_project_cannot_be_checked(self, project: Path) -> None:
        save_state(project, "s3", SessionState(dirty=["py"]))

        result = run_hook("stop_check.py", json.dumps({"session_id": "s3"}), project)

        answer = json.loads(result.stdout)
        assert answer["decision"] == "block"
        assert "uv sync" in answer["reason"]
        assert load_state(project, "s3").blocks == 1

    def test_the_stop_hook_releases_after_three_red_retries(self, project: Path) -> None:
        save_state(project, "s4", SessionState(dirty=["py"], blocks=3))
        payload = json.dumps({"session_id": "s4", "stop_hook_active": True})

        result = run_hook("stop_check.py", payload, project)

        assert "still red after 3 retries" in json.loads(result.stdout)["systemMessage"]


def test_every_hook_in_the_settings_exists() -> None:
    settings = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))

    scripts = [
        hook["args"][-1].replace("${CLAUDE_PROJECT_DIR}/", "")
        for entries in settings["hooks"].values()
        for entry in entries
        for hook in entry["hooks"]
    ]

    assert scripts
    assert all((REPO / script).exists() for script in scripts)


class TestSessionStartingPoint:
    def test_uncommitted_work_from_before_the_session_is_not_checked_at_stop(
        self, project: Path
    ) -> None:
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        (project / "old.py").write_text("x = 1\n", encoding="utf-8")

        remember_starting_point(project, "s5")
        result = run_hook("stop_check.py", json.dumps({"session_id": "s5"}), project)

        assert (result.returncode, result.stdout) == (0, "")

    def test_a_file_changed_during_the_session_is_checked(self, project: Path) -> None:
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        remember_starting_point(project, "s6")
        (project / "new.py").write_text("x = 1\n", encoding="utf-8")

        result = run_hook("stop_check.py", json.dumps({"session_id": "s6"}), project)

        assert json.loads(result.stdout)["decision"] == "block"  # no .venv here: "run uv sync"

    def test_a_resumed_session_keeps_its_pending_changes(self, project: Path) -> None:
        save_state(project, "s7", SessionState(dirty=["py"]))

        remember_starting_point(project, "s7")

        assert load_state(project, "s7").dirty == ["py"]
