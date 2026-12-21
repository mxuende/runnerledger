"""Tests for the runnerledger command-line interface (no network access)."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from runnerledger import __version__
from runnerledger.cli import STARTER_CONFIG, main
from runnerledger.config import load_config
from runnerledger.github import GitHubError
from runnerledger.runtime import build_runtime_summary
from tests.helpers import CLEAN_WORKFLOW, write_workflow


MESSY_WORKFLOW = """\
name: Messy
on: [push, pull_request]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
"""

MESSY_IDS = ["RL101", "RL102", "RL104", "RL110", "RL103", "RL105"]
RULE_IDS = [
    "RL000",
    "RL101",
    "RL102",
    "RL103",
    "RL104",
    "RL105",
    "RL106",
    "RL107",
    "RL108",
    "RL109",
    "RL110",
    "RL111",
]


@contextmanager
def _temp_dir(prefix: str = "cli-"):
    base = Path(__file__).resolve().parent.parent / ".tmp"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=prefix, dir=base, ignore_cleanup_errors=True
    ) as tmp:
        yield Path(tmp)


def _run_cli(argv: list[str]) -> tuple[int | str | None, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, stdout.getvalue(), stderr.getvalue()


def _raw_run(
    i: int = 1,
    *,
    name: str = "Messy CI",
    conclusion: str = "success",
    attempt: int = 1,
    minutes: int = 20,
) -> dict:
    return {
        "id": i,
        "name": name,
        "event": "push",
        "status": "completed",
        "conclusion": conclusion,
        "created_at": "2026-01-01T00:00:00Z",
        "run_started_at": "2026-01-01T00:00:00Z",
        "updated_at": f"2026-01-01T00:{minutes:02d}:00Z",
        "run_attempt": attempt,
        "head_branch": "main",
        "html_url": "https://example.invalid/run",
    }


def _raw_job(
    i: int = 1,
    *,
    name: str = "build",
    minutes: int = 20,
    labels: tuple[str, ...] = ("ubuntu-latest",),
    conclusion: str = "success",
) -> dict:
    return {
        "id": i,
        "name": name,
        "status": "completed",
        "conclusion": conclusion,
        "started_at": "2026-01-01T00:00:00Z",
        "completed_at": f"2026-01-01T00:{minutes:02d}:00Z",
        "labels": list(labels),
        "runner_name": "runner",
    }


def _runtime_fixture():
    runs = [
        _raw_run(
            i,
            conclusion="failure" if i <= 4 else "success",
            attempt=2 if i <= 4 else 1,
        )
        for i in range(1, 11)
    ]
    jobs = {
        i: [_raw_job(i, conclusion="failure" if i <= 4 else "success")]
        for i in range(1, 11)
    }
    return build_runtime_summary(
        "octo/messy",
        runs,
        jobs,
        days=14,
        warnings=["Rate limited; partial job data."],
    )


class CliTests(unittest.TestCase):
    def test_version_command_and_help(self):
        for argv in (["version"], ["--version"]):
            with self.subTest(argv=argv):
                code, out, err = _run_cli(argv)
                self.assertEqual(code, 0)
                self.assertEqual(out, f"runnerledger {__version__}\n")
                self.assertEqual(err, "")

        code, out, err = _run_cli([])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("usage: runnerledger", out)
        self.assertIn("scan", out)
        self.assertIn("init", out)
        self.assertIn("rules", out)
        self.assertIn("version", out)

    def test_rules_terminal_and_json_catalog(self):
        code, out, err = _run_cli(["rules"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("ID      Category     Weight  Title", out)
        self.assertIn(
            "------- ------------ ------  ------------------------------------------------",
            out,
        )
        lines = out.splitlines()
        for rule_id in RULE_IDS:
            self.assertTrue(any(line.startswith(rule_id + " ") for line in lines), rule_id)
        self.assertIn(
            "\n12 rules · docs: https://github.com/mxuende/runnerledger/blob/main/docs/rules.md",
            out,
        )
        self.assertTrue(out.endswith("docs/rules.md\n"))

        code, out, err = _run_cli(["rules", "--format", "json"])
        self.assertEqual((code, err), (0, ""))
        catalog = json.loads(out)
        self.assertEqual([rule["id"] for rule in catalog], RULE_IDS)
        for rule in catalog:
            self.assertEqual(
                set(rule),
                {"id", "title", "category", "weight", "description", "docs_url"},
            )
            self.assertTrue(rule["title"])
            self.assertTrue(rule["description"])
            self.assertTrue(rule["docs_url"].endswith("#" + rule["id"].lower()))

        code, out, err = _run_cli(["rules", "--category", "security"])
        self.assertEqual((code, err), (0, ""))
        security_lines = [line for line in out.splitlines() if line.startswith("RL")]
        self.assertEqual(
            [line.split()[0] for line in security_lines],
            ["RL105", "RL110", "RL111"],
        )
        self.assertIn("3 rules · docs:", out)

        code, out, err = _run_cli(["rules", "--category", "security", "--format", "json"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            [rule["id"] for rule in json.loads(out)],
            ["RL105", "RL110", "RL111"],
        )

        code, out, err = _run_cli(["rules", "--category", "does-not-exist"])
        self.assertEqual((code, out, err), (0, "No rules found.\n", ""))

        code, out, err = _run_cli(
            ["rules", "--category", "does-not-exist", "--format", "json"]
        )
        self.assertEqual((code, out, err), (0, "[]\n", ""))

    def test_scan_terminal_json_markdown_and_html_output(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            resolved = str(root.resolve())

            code, out, err = _run_cli(["scan", str(root), "--no-color"])
            self.assertEqual((code, err), (0, ""))
            self.assertIn(f"RunnerLedger v{__version__}  ·  CI health report", out)
            self.assertIn(f"Repository  {resolved}", out)
            self.assertIn("HEALTH SCORE    82 / 100   Grade B · Solid", out)
            self.assertIn("Workflows 1   Findings 6   Rules 12", out)
            self.assertIn("FINDINGS · 6 total", out)
            for rule_id in MESSY_IDS:
                self.assertIn(f"] {rule_id} ·", out)
            self.assertNotIn("\x1b[", out)
            self.assertTrue(out.endswith("configurable in .runnerledger.toml).\n"))

            code, out, err = _run_cli(["scan", str(root), "--format", "json"])
            self.assertEqual((code, err), (0, ""))
            data = json.loads(out)
            self.assertEqual(data["schema_version"], "1.0")
            self.assertEqual(data["repository"], resolved)
            self.assertEqual(data["summary"]["score"], 82)
            self.assertEqual(data["summary"]["grade"], "B")
            self.assertEqual(data["summary"]["findings"], 6)
            self.assertEqual([f["rule_id"] for f in data["findings"]], MESSY_IDS)
            self.assertIsNone(data["runtime"])
            self.assertEqual(data["runtime_findings"], [])
            self.assertRegex(
                data["generated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
            )
            self.assertTrue(out.startswith('{\n  "schema_version": "1.0"'))
            self.assertTrue(out.endswith("\n"))

            code, out, err = _run_cli(["scan", str(root), "--format", "markdown"])
            self.assertEqual((code, err), (0, ""))
            self.assertTrue(out.startswith(f"# RunnerLedger report — {resolved}\n"))
            self.assertIn("**CI health: 82/100 · Grade B — Solid**", out)
            self.assertIn("## Snapshot", out)
            self.assertIn("| Findings | 6 |", out)
            self.assertIn("## Findings (6)", out)
            self.assertIn(
                "### 🟡 MEDIUM · RL101 — No concurrency group cancels superseded runs",
                out,
            )
            self.assertIn(
                "| Messy | `.github/workflows/ci.yml` | pull_request, push | 1 | no | default |",
                out,
            )
            self.assertIn("## Workflows", out)
            self.assertNotIn("\x1b[", out)
            self.assertTrue(
                out.endswith("RunnerLedger only performs read-only GET requests.*\n")
            )

            code, out, err = _run_cli(["scan", str(root), "--format", "html"])
            self.assertEqual((code, err), (0, ""))
            self.assertTrue(out.startswith("<!DOCTYPE html>"))
            self.assertTrue(out.endswith("</html>\n"))
            self.assertIn(f"<title>RunnerLedger report — {resolved}</title>", out)
            self.assertIn("<strong>82</strong>", out)
            self.assertIn("Grade B · Solid", out)
            self.assertEqual(out.count('<article class="finding '), 6)
            self.assertIn("6 of 6 shown", out)
            self.assertIn('id="findingSearch"', out)
            for rule_id in MESSY_IDS:
                self.assertIn(rule_id, out)
            self.assertNotIn("\x1b[", out)

    def test_scan_clean_repository(self):
        with _temp_dir() as root:
            write_workflow(root, CLEAN_WORKFLOW)

            code, out, err = _run_cli(["scan", str(root), "--format", "json"])
            self.assertEqual((code, err), (0, ""))
            data = json.loads(out)
            self.assertEqual(data["summary"]["score"], 100)
            self.assertEqual(data["summary"]["grade"], "A")
            self.assertEqual(data["summary"]["grade_label"], "Healthy")
            self.assertEqual(data["summary"]["findings"], 0)
            self.assertEqual(data["summary"]["severity_counts"], {})
            self.assertEqual(data["findings"], [])
            self.assertEqual(data["workflows"][0]["name"], "CI")
            self.assertEqual(data["workflows"][0]["path"], ".github/workflows/ci.yml")

            code, out, err = _run_cli(["scan", str(root), "--no-color"])
            self.assertEqual((code, err), (0, ""))
            self.assertIn("HEALTH SCORE   100 / 100   Grade A · Healthy", out)
            self.assertIn("Workflows 1   Findings 0   Rules 12", out)
            self.assertIn("No findings. Nice work", out)
            self.assertNotIn("\x1b[", out)

    def test_fail_under_exit_codes_and_config_threshold(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            code, out, err = _run_cli(
                ["scan", str(root), "--format", "json", "--fail-under", "82", "--quiet"]
            )
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(out)["summary"]["score"], 82)

            code, out, err = _run_cli(
                ["scan", str(root), "--format", "json", "--fail-under", "83"]
            )
            self.assertEqual(code, 1)
            self.assertEqual(err, "runnerledger: health score 82 is below threshold 83.\n")
            self.assertEqual(json.loads(out)["summary"]["score"], 82)

            code, out, err = _run_cli(
                ["scan", str(root), "--format", "json", "--fail-under", "83", "--quiet"]
            )
            self.assertEqual(code, 1)
            self.assertEqual(err, "")
            self.assertEqual(json.loads(out)["summary"]["score"], 82)

            code, out, err = _run_cli(
                ["scan", str(root), "--format", "json", "--fail-under", "0", "--quiet"]
            )
            self.assertEqual((code, err), (0, ""))

            (root / ".runnerledger.toml").write_text(
                "[thresholds]\nmin_score = 90\n", encoding="utf-8"
            )
            code, out, err = _run_cli(["scan", str(root), "--format", "json"])
            self.assertEqual(code, 1)
            self.assertEqual(err, "runnerledger: health score 82 is below threshold 90.\n")

            code, out, err = _run_cli(
                ["scan", str(root), "--format", "json", "--fail-under", "80"]
            )
            self.assertEqual((code, err), (0, ""))

    def test_scan_argument_validation(self):
        with _temp_dir() as root:
            cases = [
                (["scan", str(root), "--days", "0"], "--days must be >= 1."),
                (["scan", str(root), "--max-runs", "0"], "--max-runs must be >= 1."),
                (
                    ["scan", str(root), "--max-workers", "17"],
                    "--max-workers must be between 1 and 16.",
                ),
                (
                    ["scan", str(root), "--max-workers", "0"],
                    "--max-workers must be between 1 and 16.",
                ),
                (
                    ["scan", str(root), "--fail-under", "101"],
                    "--fail-under must be between 0 and 100.",
                ),
            ]
            for argv, message in cases:
                with self.subTest(argv=argv[2:]):
                    code, out, err = _run_cli(argv)
                    self.assertEqual(code, 2)
                    self.assertEqual(out, "")
                    self.assertIn(message, err)
                    self.assertIn("usage: runnerledger", err)

    def test_missing_path_and_config_errors(self):
        with _temp_dir() as root:
            missing = root / "missing"
            code, out, err = _run_cli(["scan", str(missing)])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertEqual(
                err,
                "runnerledger: Repository path does not exist or is not a directory: "
                f"{missing.resolve()}\n",
            )

            missing_config = root / "missing.toml"
            code, out, err = _run_cli(
                ["scan", str(root), "--config", str(missing_config)]
            )
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertEqual(
                err,
                f"runnerledger: config error: Config file not found: {missing_config}\n",
            )

            bad_config = root / "bad.toml"
            bad_config.write_text("[scan]\ndays = 0\n", encoding="utf-8")
            code, out, err = _run_cli(["scan", str(root), "--config", str(bad_config)])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertEqual(err, "runnerledger: config error: scan.days must be >= 1.\n")

    def test_init_creates_starter_config_and_force_overwrites(self):
        with _temp_dir() as root:
            project = root / "project"
            target = project / ".runnerledger.toml"
            code, out, err = _run_cli(["init", str(project)])
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(
                out,
                f"Created {target}\nNext: runnerledger scan . --runtime owner/repo\n",
            )
            self.assertTrue(target.is_file())
            self.assertEqual(target.read_text(encoding="utf-8"), STARTER_CONFIG)
            self.assertTrue(STARTER_CONFIG.startswith("# RunnerLedger configuration"))
            self.assertIn("[scan]", STARTER_CONFIG)
            self.assertIn("[rates]", STARTER_CONFIG)
            self.assertIn("[thresholds]", STARTER_CONFIG)

            loaded = load_config(root=project)
            self.assertEqual(loaded.days, 30)
            self.assertEqual(loaded.max_runs, 100)
            self.assertEqual(loaded.max_workers, 4)
            self.assertEqual(loaded.min_score, 70)
            self.assertEqual(loaded.cache_dir, ".runnerledger/cache")
            self.assertEqual(loaded.ignore_rules, [])
            self.assertEqual(loaded.ignore_workflows, [])
            self.assertEqual(
                loaded.rates, {"linux": 0.008, "windows": 0.016, "macos": 0.08}
            )

            target.write_text("# user edited\n", encoding="utf-8")
            code, out, err = _run_cli(["init", str(project)])
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertEqual(
                err,
                f"runnerledger: {target} already exists (use --force to overwrite).\n",
            )
            self.assertEqual(target.read_text(encoding="utf-8"), "# user edited\n")

            code, out, err = _run_cli(["init", str(project), "--force"])
            self.assertEqual((code, err), (0, ""))
            self.assertIn(f"Created {target}\n", out)
            self.assertEqual(target.read_text(encoding="utf-8"), STARTER_CONFIG)

            custom = root / "nested" / "deeper" / "custom.toml"
            code, out, err = _run_cli(["init", str(custom)])
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(
                out,
                f"Created {custom}\nNext: runnerledger scan . --runtime owner/repo\n",
            )
            self.assertEqual(custom.read_text(encoding="utf-8"), STARTER_CONFIG)

    def test_runtime_scan_uses_mocked_fetch_and_forwards_options(self):
        runtime = _runtime_fixture()
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary", return_value=runtime
            ) as fetch:
                code, out, err = _run_cli(
                    [
                        "scan",
                        str(root),
                        "--format",
                        "json",
                        "--runtime",
                        "octo/messy",
                        "--days",
                        "7",
                        "--max-runs",
                        "5",
                        "--max-workers",
                        "2",
                        "--token",
                        "tok",
                        "--no-cache",
                        "--ignore-rule",
                        "RT204",
                        "--quiet",
                    ]
                )
            self.assertEqual((code, err), (0, ""))
            fetch.assert_called_once_with(
                "octo/messy",
                days=7,
                max_runs=5,
                max_workers=2,
                rates={"linux": 0.008, "windows": 0.016, "macos": 0.08},
                token="tok",
                cache_dir=None,
                progress=None,
            )
            data = json.loads(out)
            self.assertTrue(data["summary"]["runtime_available"])
            self.assertEqual(data["summary"]["score"], 71)
            self.assertEqual(data["summary"]["grade"], "C")
            self.assertEqual(data["summary"]["grade_label"], "Needs attention")
            self.assertEqual(data["summary"]["findings"], 10)
            self.assertEqual(
                data["summary"]["severity_counts"],
                {"high": 1, "medium": 7, "low": 2},
            )
            self.assertEqual(data["runtime"]["repo"], "octo/messy")
            self.assertEqual(data["runtime"]["window_days"], 14)
            self.assertEqual(
                [f["rule_id"] for f in data["runtime_findings"]],
                ["RT201", "RT202", "RT203", "RT206"],
            )
            self.assertEqual(
                [f["rule_id"] for f in data["findings"]],
                [
                    "RT201",
                    "RL101",
                    "RL102",
                    "RL104",
                    "RL110",
                    "RT202",
                    "RT203",
                    "RT206",
                    "RL103",
                    "RL105",
                ],
            )
            self.assertEqual(data["errors"], [])
            self.assertEqual(data["warnings"], ["Rate limited; partial job data."])

    def test_runtime_progress_is_wired_to_fetch(self):
        runtime = _runtime_fixture()

        def fake_fetch(repo, **kwargs):
            self.assertEqual(repo, "octo/messy")
            progress = kwargs["progress"]
            progress(1, 2)
            progress(2, 2)
            return runtime

        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary", side_effect=fake_fetch
            ) as fetch:
                code, out, err = _run_cli(
                    ["scan", str(root), "--format", "json", "--runtime", "octo/messy"]
                )
            self.assertEqual(code, 0)
            self.assertEqual(
                err,
                "\rFetching job data from GitHub: 1/2 runs"
                "\rFetching job data from GitHub: 2/2 runs\n",
            )
            self.assertEqual(json.loads(out)["summary"]["score"], 71)
            kwargs = fetch.call_args.kwargs
            self.assertEqual(fetch.call_args.args, ("octo/messy",))
            self.assertEqual(kwargs["days"], 30)
            self.assertEqual(kwargs["max_runs"], 100)
            self.assertEqual(kwargs["max_workers"], 4)
            self.assertEqual(kwargs["cache_dir"], ".runnerledger/cache")
            self.assertIsNone(kwargs["token"])
            self.assertTrue(callable(kwargs["progress"]))

    def test_runtime_failure_is_a_warning_and_nonzero_by_default(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary",
                side_effect=GitHubError("rate limited"),
            ):
                code, out, err = _run_cli(
                    ["scan", str(root), "--format", "json", "--runtime", "octo/messy"]
                )
            self.assertEqual(code, 2)
            self.assertIn("runnerledger: warning: rate limited", err)
            self.assertIn("--allow-runtime-failure", err)
            data = json.loads(out)
            self.assertIsNone(data["runtime"])
            self.assertEqual(data["runtime_findings"], [])
            self.assertFalse(data["summary"]["runtime_available"])
            self.assertEqual(data["summary"]["score"], 82)
            self.assertEqual(data["errors"], ["Runtime analysis skipped: rate limited"])

            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary",
                side_effect=GitHubError("rate limited"),
            ):
                code, out, err = _run_cli(
                    [
                        "scan",
                        str(root),
                        "--format",
                        "json",
                        "--runtime",
                        "octo/messy",
                        "--quiet",
                    ]
                )
            self.assertEqual((code, err), (2, ""))
            self.assertEqual(json.loads(out)["summary"]["score"], 82)

            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary",
                side_effect=GitHubError("rate limited"),
            ):
                code, out, err = _run_cli(
                    [
                        "scan",
                        str(root),
                        "--format",
                        "json",
                        "--runtime",
                        "octo/messy",
                        "--allow-runtime-failure",
                    ]
                )
            self.assertEqual((code, err), (0, "runnerledger: warning: rate limited\n"))
            self.assertEqual(json.loads(out)["summary"]["score"], 82)

    def test_ignore_rule_merges_with_config(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            (root / ".runnerledger.toml").write_text(
                '[scan]\nignore_rules = ["RL101", "RL101"]\n', encoding="utf-8"
            )
            code, out, err = _run_cli(
                [
                    "scan",
                    str(root),
                    "--format",
                    "json",
                    "--ignore-rule",
                    "RL102",
                    "--ignore-rule",
                    "RL101",
                ]
            )
            self.assertEqual((code, err), (0, ""))
            data = json.loads(out)
            self.assertEqual(data["config"]["ignore_rules"], ["RL101", "RL102"])
            self.assertEqual(
                [f["rule_id"] for f in data["findings"]],
                ["RL104", "RL110", "RL103", "RL105"],
            )
            self.assertEqual(data["summary"]["score"], 91)

    def test_output_files_and_html_dashboard(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            report = root / "out" / "nested" / "report.md"
            code, out, err = _run_cli(
                ["scan", str(root), "--format", "markdown", "-o", str(report)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(err, f"Wrote markdown report to {report}\n")
            text = report.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# RunnerLedger report — "))
            self.assertIn("**CI health: 82/100 · Grade B — Solid**", text)
            self.assertTrue(
                text.endswith("RunnerLedger only performs read-only GET requests.*\n")
            )

            html_path = root / "out" / "report.html"
            dashboard = root / "out" / "dashboard.html"
            code, out, err = _run_cli(
                [
                    "scan",
                    str(root),
                    "--format",
                    "html",
                    "-o",
                    str(html_path),
                    "--html",
                    str(dashboard),
                    "--quiet",
                ]
            )
            self.assertEqual((code, out, err), (0, "", ""))
            self.assertTrue(html_path.is_file())
            self.assertTrue(dashboard.is_file())
            html_text = html_path.read_text(encoding="utf-8")
            self.assertEqual(html_text, dashboard.read_text(encoding="utf-8"))
            self.assertTrue(html_text.startswith("<!DOCTYPE html>"))

            json_path = root / "out" / "report.json"
            dashboard2 = root / "out" / "dashboard2.html"
            code, out, err = _run_cli(
                [
                    "scan",
                    str(root),
                    "--format",
                    "json",
                    "-o",
                    str(json_path),
                    "--html",
                    str(dashboard2),
                ]
            )
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            self.assertEqual(
                err,
                f"Wrote json report to {json_path}\n"
                f"Wrote HTML dashboard to {dashboard2}\n",
            )
            self.assertEqual(
                json.loads(json_path.read_text(encoding="utf-8"))["summary"]["score"],
                82,
            )
            self.assertTrue(dashboard2.is_file())

            code, out, err = _run_cli(["scan", str(root), "-o", str(root)])
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertTrue(err.startswith("runnerledger: could not write report: "))


if __name__ == "__main__":
    unittest.main()
