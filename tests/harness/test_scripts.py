import importlib.util
import json
import logging
import os
import py_compile
import sys
from pathlib import Path

import check
import contracts_gen
import coverage_gate
import dataset_post
import db
import deadcode
import dev
import dev_stop
import env_init
import envfile
import llm_eval
import llm_usage
import pnpm
import postgres_port
import preflight
import pytest


class TestEnvfile:
    def test_parses_keys_values_comments_and_quotes(self) -> None:
        text = "# comment\nA=1\nexport B=\"two words\"\n\nC='x'\nbroken line\nD=\n"

        assert envfile.parse_env(text) == {"A": "1", "B": "two words", "C": "x", "D": ""}

    def test_keeps_a_variable_already_set(self, tmp_path: Path) -> None:
        env_file = tmp_path / ".env"
        env_file.write_text("A=from-file\nB=from-file\n", encoding="utf-8")

        result = envfile.environment(env_file, base={"A": "from-env"})

        assert (result["A"], result["B"]) == ("from-env", "from-file")


class TestEnvInit:
    def test_creates_env_from_the_example(self, tmp_path: Path) -> None:
        (tmp_path / ".env.example").write_text("A=1\n", encoding="utf-8")

        assert env_init.init_env(tmp_path) == "created"
        assert (tmp_path / ".env").read_text(encoding="utf-8") == "A=1\n"

    def test_never_overwrites_an_existing_env(self, tmp_path: Path) -> None:
        (tmp_path / ".env.example").write_text("A=1\n", encoding="utf-8")
        (tmp_path / ".env").write_text("A=secret\n", encoding="utf-8")

        assert env_init.init_env(tmp_path) == "exists"
        assert (tmp_path / ".env").read_text(encoding="utf-8") == "A=secret\n"

    def test_reports_a_missing_example(self, tmp_path: Path) -> None:
        assert env_init.init_env(tmp_path) == "no_example"


class TestPreflight:
    @pytest.mark.parametrize(
        ("version", "status"), [((3, 14, 3), "ok"), ((3, 15, 0), "ok"), ((3, 13, 9), "fail")]
    )
    def test_checks_the_python_version(self, version: tuple[int, int, int], status: str) -> None:
        assert preflight.check_python(version).status == status

    def test_names_missing_keys_without_ever_showing_a_value(self) -> None:
        content = "DATABASE_URL=postgresql://app:s3cret@h/db\nPORT=3000\nANTHROPIC_API_KEY=sk-ant-x"

        result = preflight.check_env_content(content)

        assert result.status == "fail"
        assert "DATABASE_URL_TEST" in result.detail
        assert "s3cret" not in result.detail
        assert "sk-ant" not in result.detail

    def test_warns_about_an_optional_key_left_empty(self) -> None:
        keys = "\n".join(f"{key}=x" for key in preflight.REQUIRED_ENV_KEYS)

        result = preflight.check_env_content(keys + "\nANTHROPIC_API_KEY=")

        assert (result.status, result.detail) == (
            "warn",
            "to fill in when needed: ANTHROPIC_API_KEY",
        )

    def test_sends_to_env_init_when_env_is_missing(self) -> None:
        assert "env-init" in preflight.check_env_content(None).detail

    def test_finds_the_head_revision_from_the_migration_files(self) -> None:
        sources = [
            'revision: str = "0001"\ndown_revision: str | None = None',
            'revision: str = "0002"\ndown_revision: str | Sequence[str] | None = "0001"',
        ]

        assert preflight.head_revisions(sources) == {"0002"}

    def test_the_head_of_the_real_migrations_is_known(self) -> None:
        sources = [path.read_text(encoding="utf-8") for path in preflight.MIGRATIONS.glob("*.py")]

        assert len(preflight.head_revisions(sources)) == 1

    def test_a_pending_dev_migration_fails_a_pending_test_one_warns(self) -> None:
        assert preflight.migrations_check("app", "0001", {"0002"}).status == "fail"
        assert preflight.migrations_check("app_test", None, {"0002"}).status == "warn"
        assert preflight.migrations_check("app", "0002", {"0002"}).status == "ok"

    def test_names_whoever_holds_the_postgresql_port(self) -> None:
        owner = postgres_port.PortOwner("container", name="other-db-1", project="other")

        assert "docker stop other-db-1" in preflight.stopped_database_check(owner).detail
        assert "db-up" in preflight.stopped_database_check(None).detail
        assert (
            "not healthy" in preflight.stopped_database_check(postgres_port.PortOwner("own")).detail
        )

    @pytest.mark.parametrize(
        ("code", "output", "status"),
        [
            (0, "", "ok"),
            (1, "New upgrade operations detected: [...]", "fail"),
            (1, "connection refused", "warn"),
            (None, "", "warn"),
        ],
    )
    def test_reports_schema_drift(self, code: int | None, output: str, status: str) -> None:
        assert preflight.drift_check(code, output).status == status

    def test_embeddings_are_optional_but_need_their_model(self) -> None:
        assert preflight.embeddings_check("", "").status == "ok"
        assert preflight.embeddings_check("healthy", "NAME\nbge-m3:latest").status == "ok"
        assert preflight.embeddings_check("healthy", "NAME\n").status == "warn"

    def test_aligns_the_report(self) -> None:
        report = preflight.format_report(
            [preflight.Check("Python", "ok", "3.14"), preflight.Check(".env", "fail", "missing")]
        )

        assert report.splitlines() == ["✔ Python  3.14", "✖ .env    missing"]


class TestDevStop:
    NETSTAT = (
        "  Proto  Local Address          Foreign Address        State           PID\r\n"
        "  TCP    0.0.0.0:3000           0.0.0.0:0              LISTENING       1200\r\n"
        "  TCP    127.0.0.1:5173         0.0.0.0:0              ABHÖREN         1300\r\n"
        "  TCP    [::]:3100              [::]:0                 LISTENING       1400\r\n"
        "  TCP    127.0.0.1:3000         127.0.0.1:50000        ESTABLISHED     1200\r\n"
        "  UDP    0.0.0.0:5174           *:*                                    1500\r\n"
        "  TCP    0.0.0.0:8080           0.0.0.0:0              LISTENING       1600\r\n"
    )

    def test_reads_listening_sockets_whatever_the_locale(self) -> None:
        found = dev_stop.parse_netstat(self.NETSTAT, dev_stop.DEV_SERVER_PORTS)

        assert found == [(3000, 1200), (5173, 1300), (3100, 1400)]

    def test_reads_one_process_or_a_list_from_powershell(self) -> None:
        single = '{"ProcessId": 5, "ParentProcessId": 1, "Name": "node.exe", "CommandLine": null}'

        assert dev_stop.parse_process_json(single) == [dev_stop.ProcessInfo(5, 1, "node.exe", "")]
        assert dev_stop.parse_process_json("") == []

    def test_reads_ps_and_lsof(self) -> None:
        processes = dev_stop.parse_ps("  10     1 /usr/bin/node node vite\n")
        listeners = dev_stop.parse_lsof("p10\ncnode\nn127.0.0.1:5173\nn*:9999\n", [5173])

        assert processes == [dev_stop.ProcessInfo(10, 1, "node", "node vite")]
        assert listeners == [dev_stop.Listener(5173, 10, "node")]

    def test_stops_a_reloaded_server_through_its_topmost_watcher(self) -> None:
        processes = [
            dev_stop.ProcessInfo(1, 0, "pwsh.exe", "pwsh"),
            dev_stop.ProcessInfo(2, 1, "python.exe", "python scripts/dev.py"),
            dev_stop.ProcessInfo(
                3, 2, "python.exe", "python -m uvicorn api.main:create_app --reload"
            ),
            dev_stop.ProcessInfo(4, 3, "python.exe", "python -c from multiprocessing.spawn"),
        ]

        assert dev_stop.stop_target(4, processes) == 2

    def test_stops_our_servers_once_and_leaves_the_others(self) -> None:
        listeners = [
            dev_stop.Listener(3000, 7, "python.exe"),
            dev_stop.Listener(3100, 7, "python.exe"),
            dev_stop.Listener(5173, 8, "node.exe"),
            dev_stop.Listener(5174, 9, "postgres.exe"),
        ]

        plan = dev_stop.plan_stops(listeners)

        assert [listener.pid for listener in plan.stop] == [7, 8]
        assert [listener.pid for listener in plan.skip] == [9]


class TestPostgresPort:
    def test_recognizes_our_own_container(self) -> None:
        output = "python-mvp-starter-db-1\tpython-mvp-starter\n"

        assert postgres_port.publisher_owner(output, "python-mvp-starter-db-1") == (
            postgres_port.PortOwner("own")
        )

    def test_names_another_projects_container(self) -> None:
        owner = postgres_port.publisher_owner("other-db-1\tother\n", "ours-db-1")

        assert owner == postgres_port.PortOwner("container", name="other-db-1", project="other")

    def test_no_container_publishes_the_port(self) -> None:
        assert postgres_port.publisher_owner("", "ours-db-1") is None

    def test_has_no_hint_when_nothing_is_in_the_way(self) -> None:
        assert postgres_port.port_owner_hint(postgres_port.PortOwner("free")) is None
        assert "outside Docker" in (
            postgres_port.port_owner_hint(postgres_port.PortOwner("process")) or ""
        )


def coverage_entry(statements: float, branches: int, functions: list[int]) -> dict[str, object]:
    return {
        "summary": {
            "percent_statements_covered": statements,
            "num_branches": branches,
            "percent_branches_covered": 50.0,
        },
        "functions": {
            "": {"summary": {"num_statements": 1, "covered_lines": 0}},
            **{
                f"f{index}": {"summary": {"num_statements": 2, "covered_lines": covered}}
                for index, covered in enumerate(functions)
            },
        },
    }


class TestCoverageGate:
    def test_holds_the_core_to_80_percent_on_every_metric(self) -> None:
        report = {
            "files": {
                "apps\\api\\src\\api\\domain\\x.py": coverage_entry(90.0, 4, [1, 0, 1, 1, 1]),
            }
        }

        found = coverage_gate.violations(coverage_gate.file_coverages(report))

        assert found == ["apps/api/src/api/domain/x.py: branches 50% < 80%"]

    def test_holds_other_files_to_a_60_percent_floor(self) -> None:
        report = {
            "files": {
                "apps/api/src/api/http/routes/x.py": coverage_entry(55.0, 4, [1]),
                "apps/api/src/api/infrastructure/y.py": coverage_entry(65.0, 0, [1, 0]),
            }
        }

        found = coverage_gate.violations(coverage_gate.file_coverages(report))

        assert found == [
            "apps/api/src/api/http/routes/x.py: statements 55% < 60%",
            "apps/api/src/api/infrastructure/y.py: functions 50% < 60%",
        ]

    def test_a_file_no_test_imports_fails(self) -> None:
        report = {"files": {"apps/api/src/api/application/new.py": coverage_entry(0.0, 0, [0])}}

        assert coverage_gate.violations(coverage_gate.file_coverages(report))


class TestCheck:
    def test_selects_checks_by_scope_and_name(self) -> None:
        checks = check.all_checks(with_web=True)

        assert {item.scope for item in check.select(checks, ["web"])} == {"web"}
        assert [item.name for item in check.select(checks, ["py"], ["ty"])] == ["ty"]
        assert check.select(checks, []) == ()

    def test_runs_every_check_and_reports_only_the_failures(self) -> None:
        checks = check.select(check.all_checks(with_web=False), ["py"], ["ruff", "ty"])

        def fake(item: check.Check) -> check.Outcome:
            return check.Outcome(item, item.name == "ruff", f"{item.name} output", 0.1)

        outcomes = check.run_all(checks, runner=fake)

        assert check.failure_report(outcomes) == "## ty\nty output"

    def test_keeps_the_end_of_a_test_runner_output(self) -> None:
        pytest_check = check.Check("pytest", "py", ("x",), keep="tail")
        outcome = check.Outcome(pytest_check, passed=False, output="a" * 10 + "SUMMARY", seconds=1)

        assert check.excerpt(outcome, limit=7).endswith("SUMMARY")

    def test_web_checks_need_the_web_app_and_its_dependencies(self, tmp_path: Path) -> None:
        assert check.web_ready(tmp_path) is False


OPENAPI_SAMPLE = {
    "components": {
        "schemas": {
            "ThingDto": {
                "type": "object",
                "required": ["id", "kind", "tags", "createdAt"],
                "properties": {
                    "id": {"type": "string", "format": "uuid"},
                    "kind": {"$ref": "#/components/schemas/Kind"},
                    "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                    "createdAt": {"type": "string", "format": "date-time"},
                    "note": {"anyOf": [{"type": "string", "maxLength": 9}, {"type": "null"}]},
                    "counts": {"type": "object", "additionalProperties": {"type": "integer"}},
                },
            },
            "Kind": {"type": "string", "enum": ["a", "b"]},
            "CreateThing": {
                "type": "object",
                "additionalProperties": False,
                "required": ["path"],
                "properties": {"path": {"type": "string", "pattern": "^/[a-z]+$"}},
            },
        }
    }
}


class TestContractsGen:
    def test_names_dto_schemas_like_the_ts_starter(self) -> None:
        assert contracts_gen.names_for("CategoryDto") == ("CategorySchema", "CategoryDto")
        assert contracts_gen.names_for("CreateCategoryRequest") == (
            "CreateCategoryRequestSchema",
            "CreateCategoryRequest",
        )

    def test_generates_zod_with_references_declared_first(self) -> None:
        code = contracts_gen.generate_zod(OPENAPI_SAMPLE)

        assert code.index("export const KindSchema") < code.index("export const ThingSchema")
        assert "kind: KindSchema," in code
        assert "id: z.uuid()," in code
        assert "createdAt: z.iso.datetime()," in code
        assert "tags: z.array(z.string()).max(5)," in code
        assert "note: z.string().max(9).nullable().optional()," in code
        assert "counts: z.record(z.string(), z.number().int()).optional()," in code
        assert "export const CreateThingSchema = z.strictObject({" in code
        assert r"path: z.string().regex(/^\/[a-z]+$/)," in code
        assert "export type ThingDto = z.infer<typeof ThingSchema>;" in code

    def test_refuses_a_schema_it_cannot_translate_faithfully(self) -> None:
        document = {"components": {"schemas": {"X": {"type": "object", "properties": {"y": {}}}}}}

        with pytest.raises(contracts_gen.UnsupportedSchemaError, match=r"X\.y"):
            contracts_gen.generate_zod(document)

    def test_refuses_two_schemas_exported_under_the_same_name(self) -> None:
        zone = {"type": "string", "enum": ["a", "b"]}
        document = {"components": {"schemas": {"Zone": zone, "ZoneDto": {"type": "object"}}}}

        refused = "Zone and ZoneDto would both export ZoneSchema"
        with pytest.raises(contracts_gen.UnsupportedSchemaError, match=refused):
            contracts_gen.generate_zod(document)

    def test_reports_a_refused_schema_without_a_traceback(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def refuse() -> dict[Path, str]:
            raise contracts_gen.UnsupportedSchemaError("Zone and ZoneDto would both export X")

        # generated_files builds the real API: replaced, nothing to inject instead.
        monkeypatch.setattr(contracts_gen, "generated_files", refuse)

        assert contracts_gen.main([]) == 1
        assert "contracts-gen: Zone and ZoneDto" in capsys.readouterr().err

    def test_finds_the_stale_files(self, tmp_path: Path) -> None:
        fresh, stale, missing = tmp_path / "a", tmp_path / "b", tmp_path / "c"
        fresh.write_text("same", encoding="utf-8")
        stale.write_text("old", encoding="utf-8")

        found = contracts_gen.stale_files({fresh: "same", stale: "new", missing: "x"})

        assert found == [stale, missing]

    def test_the_committed_contracts_are_up_to_date(self) -> None:
        assert contracts_gen.stale_files(contracts_gen.generated_files()) == []


def test_deadcode_keeps_unused_code_and_drops_field_noise() -> None:
    output = (
        "a.py:1: unused function 'helper' (60% confidence)\n"
        "a.py:2: unused variable 'model_config' (60% confidence)\n"
        "a.py:3: unused attribute 'name' (60% confidence)\n"
        "a.py:4: unused import 'os' (90% confidence)\n"
    )

    assert deadcode.reported_findings(output) == [
        "a.py:1: unused function 'helper' (60% confidence)",
        "a.py:4: unused import 'os' (90% confidence)",
    ]


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["new", "create_tag"], ["revision", "--autogenerate", "-m", "create_tag"]),
        (["migrate"], ["upgrade", "head"]),
        (["rollback"], ["downgrade", "-1"]),
        (["check"], ["check"]),
        (["new", "Bad Name"], None),
        (["new"], None),
        (["migrate", "extra"], None),
        ([], None),
    ],
)
def test_db_translates_actions_to_alembic(argv: list[str], expected: list[str] | None) -> None:
    assert db.alembic_arguments(argv) == expected


class TestDbSteps:
    def test_prints_each_migration_step_and_nothing_else(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        steps = db.Steps()

        for message in ("Will assume transactional DDL.", "Running upgrade 0001 -> 0002, x"):
            steps.handle(logging.makeLogRecord({"msg": message}))

        assert (steps.count, capsys.readouterr().out) == (1, "Running upgrade 0001 -> 0002, x\n")


class TestLlmUsage:
    LINE = json.dumps(
        {
            "event": "claude call",
            "time": "2026-12-10T10:00:00Z",
            "claude": {
                "model": "claude-opus-5-5",
                "served_by": "claude-opus-5-5",
                "outcome": "ok",
                "duration_ms": 900,
                "input_tokens": 1000,
                "output_tokens": 200,
                "cache_read_tokens": 3000,
                "cache_write_tokens": 0,
                "estimated_cost_usd": 0.0086,
            },
        }
    )

    def test_reads_only_claude_call_lines(self) -> None:
        assert llm_usage.parse_claude_call('{"event": "category created"}') is None
        assert llm_usage.parse_claude_call("not json") is None
        call = llm_usage.parse_claude_call(self.LINE)
        assert call is not None
        assert (call.model, call.cache_read_tokens) == ("claude-opus-5-5", 3000)

    def test_sums_per_model_in_integer_micro_dollars(self) -> None:
        call = llm_usage.parse_claude_call(self.LINE)
        assert call is not None

        summary = llm_usage.summarize([call, call, call])

        assert summary.calls == 3
        assert summary.models["claude-opus-5-5"].cost_micro_usd == 25_800
        assert "Estimated cost: $0.0258" in llm_usage.format_summary(summary)

    def test_filters_by_date(self) -> None:
        call = llm_usage.parse_claude_call(self.LINE)
        assert call is not None

        assert llm_usage.summarize([call], since="2026-12-11").calls == 0


class TestDatasetPost:
    @pytest.mark.parametrize("route", ["/api/tags/import", "/api/a/b-c", "api/tags/import"])
    def test_accepts_an_api_route_with_or_without_its_leading_slash(self, route: str) -> None:
        assert dataset_post.check_route(route) is None
        assert dataset_post.route_path(route) == "/" + route.removeprefix("/")

    @pytest.mark.parametrize(
        "route", ["/api/../x", "/other", "/api/x?y=1", "http://h/api/x", "api/../x", "other"]
    )
    def test_refuses_anything_else(self, route: str) -> None:
        assert dataset_post.check_route(route) is not None

    def test_says_how_to_pass_a_route_git_bash_rewrote(self) -> None:
        problem = dataset_post.check_route("C:/Program Files/Git/api/notes/import")

        assert problem is not None
        assert "without the leading slash" in problem
        assert "MSYS_NO_PATHCONV=1" in problem

    def test_sends_plain_http_to_this_machine_only(self) -> None:
        assert dataset_post.check_api_url("http://127.0.0.1:3000") is None
        assert dataset_post.check_api_url("https://api.example.com") is None
        assert dataset_post.check_api_url("http://api.example.com") is not None
        assert dataset_post.check_api_url("ftp://127.0.0.1") is not None

    def test_reads_a_json_array_only(self, tmp_path: Path) -> None:
        good, bad = tmp_path / "good.json", tmp_path / "bad.json"
        good.write_text('[{"id": 1}]', encoding="utf-8")
        bad.write_text('{"records": []}', encoding="utf-8")

        assert dataset_post.read_records(good) == [{"id": 1}]
        assert dataset_post.read_records(bad) == "expected a JSON array of records"
        assert "not found" in str(dataset_post.read_records(tmp_path / "missing.json"))


class TestDev:
    def test_shows_a_json_log_line_readably(self) -> None:
        line = json.dumps(
            {
                "event": "category created",
                "level": "info",
                "time": "2026-12-10T09:30:00.123Z",
                "category_id": "x",
            }
        )

        assert dev.readable(line) == "09:30:00 info    category created  category_id=x"
        assert dev.readable("INFO: uvicorn started") == "INFO: uvicorn started"

    def test_serves_the_api_on_the_port_from_env_and_reloads_it_itself(self) -> None:
        command = dev.api_command("3005")

        # uvicorn's own reload hangs on Windows: dev.py restarts the API on a change.
        assert "--reload" not in command
        assert command[command.index("--port") + 1] == "3005"

    def test_sees_a_python_file_added_removed_or_changed(self, tmp_path: Path) -> None:
        kept, edited, removed = tmp_path / "kept.py", tmp_path / "edited.py", tmp_path / "gone.py"
        for path in (kept, edited, removed):
            path.write_text("x = 1\n", encoding="utf-8")
        (tmp_path / "notes.txt").write_text("not python", encoding="utf-8")
        before = dev.source_state(tmp_path)

        # Same second, same mtime on a coarse clock: the size still tells the edit apart.
        edited.write_text("x = 22\n", encoding="utf-8")
        os.utime(edited, ns=(before[edited][0], before[edited][0]))
        removed.unlink()
        added = tmp_path / "pkg" / "added.py"
        added.parent.mkdir()
        added.write_text("", encoding="utf-8")

        assert dev.changed_files(before, dev.source_state(tmp_path)) == sorted(
            [edited, removed, added]
        )
        assert dev.changed_files(before, before) == []

    def test_drops_the_cached_bytecode_of_the_changed_files(self, tmp_path: Path) -> None:
        source = tmp_path / "rule.py"
        source.write_text('ZONE = "urgent"\n', encoding="utf-8")
        py_compile.compile(str(source), doraise=True)
        cached = Path(importlib.util.cache_from_source(str(source)))
        assert cached.exists()

        dev.drop_bytecode([source, tmp_path / "removed.py"])

        assert not cached.exists()


class TestPnpm:
    def test_runs_pnpm_found_on_the_path_and_returns_its_exit_code(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The .cmd shim poe can't start is replaced by any executable the PATH lookup returns.
        monkeypatch.setattr(pnpm.shutil, "which", lambda _name: sys.executable)

        assert pnpm.main(["-c", "import sys; sys.exit(3)"]) == 3

    def test_says_how_to_install_pnpm_when_it_is_missing(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(pnpm.shutil, "which", lambda _name: None)

        assert pnpm.main(["--version"]) == 127
        assert "corepack enable pnpm" in capsys.readouterr().err


class TestLlmEval:
    def test_runs_only_an_eval_of_the_evals_folder(self, tmp_path: Path) -> None:
        outside = tmp_path / "x_eval.py"
        outside.write_text("", encoding="utf-8")

        assert llm_eval.eval_file(str(outside)) is None
        assert llm_eval.eval_file("scripts/check.py") is None
        assert llm_eval.eval_file("apps/api/evals/missing_eval.py") is None

    def test_explains_its_usage_without_arguments(self) -> None:
        assert llm_eval.main([]) == 2
