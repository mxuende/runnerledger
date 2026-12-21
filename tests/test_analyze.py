"""Tests for the analyze() orchestration and the JSON report schema."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from runnerledger import __version__
from runnerledger.analyze import AnalysisResult, analyze, result_to_dict
from runnerledger.config import Config
from runnerledger.github import GitHubError
from runnerledger.models import finding_sort_key
from runnerledger.runtime import build_runtime_summary, runtime_findings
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

RUNTIME_KEYS = [
    "repo",
    "window_days",
    "generated_at",
    "runs_analyzed",
    "completed_runs",
    "failed_runs",
    "cancelled_runs",
    "retry_runs",
    "rerun_attempts",
    "jobs_analyzed",
    "failed_jobs",
    "billable_minutes",
    "billable_usd",
    "failed_billable_minutes",
    "failed_billable_usd",
    "by_os",
    "median_duration_seconds",
    "p95_duration_seconds",
    "failure_rate",
    "workflows",
    "jobs",
    "warnings",
    "partial",
]


@contextmanager
def _temp_dir(prefix: str = "analyze-"):
    base = Path(__file__).resolve().parent.parent / ".tmp"
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=prefix, dir=base, ignore_cleanup_errors=True
    ) as tmp:
        yield Path(tmp)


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


class AnalyzeTests(unittest.TestCase):
    def test_clean_repository(self):
        with _temp_dir() as root:
            workflow_path = write_workflow(root, CLEAN_WORKFLOW)
            self.assertTrue(workflow_path.is_file())

            result = analyze(root)

            self.assertEqual(result.root, str(root.resolve()))
            self.assertRegex(result.generated_at, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
            self.assertEqual(result.config, Config())
            self.assertEqual([w.path for w in result.workflows], [".github/workflows/ci.yml"])
            self.assertEqual(result.workflows[0].name, "CI")
            self.assertEqual(result.workflows[0].trigger_names, ["push"])
            self.assertEqual(list(result.workflows[0].jobs), ["test"])
            self.assertEqual(result.findings, [])
            self.assertIsNone(result.runtime)
            self.assertIsNone(result.runtime_error)
            self.assertEqual(result.warnings, [])
            self.assertEqual(result.errors, [])
            self.assertEqual(
                (result.workflow_count, result.finding_count, result.rule_count),
                (1, 0, 12),
            )

            score = result.score
            self.assertIsNotNone(score)
            self.assertEqual(score.score, 100)
            self.assertEqual(score.grade, "A")
            self.assertEqual(score.grade_label, "Healthy")
            self.assertEqual(score.static_score, 100.0)
            self.assertIsNone(score.runtime_score)
            self.assertEqual(
                score.summary,
                "Static hygiene 100/100. Add runtime data with --runtime for the full score.",
            )
            self.assertEqual([component.key for component in score.components], ["static"])

    def test_messy_repository_findings_order_and_score(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            result = analyze(root)

            self.assertEqual([finding.rule_id for finding in result.findings], MESSY_IDS)
            self.assertEqual(
                [finding.severity for finding in result.findings],
                ["medium", "medium", "medium", "medium", "low", "low"],
            )
            self.assertEqual(result.finding_count, 6)
            self.assertEqual(result.workflow_count, 1)
            self.assertEqual(result.rule_count, 12)
            self.assertEqual(result.warnings, [])
            self.assertEqual(result.errors, [])
            self.assertIsNone(result.runtime)
            self.assertIsNone(result.runtime_error)

            by_id = {finding.rule_id: finding for finding in result.findings}
            for finding in result.findings:
                self.assertEqual(finding.workflow, ".github/workflows/ci.yml")
                self.assertTrue(finding.title)
                self.assertTrue(finding.message)
                self.assertTrue(finding.suggestion)
                self.assertTrue(finding.docs_url.endswith("#" + finding.rule_id.lower()))
                self.assertGreater(finding.weight, 0)

            self.assertEqual(by_id["RL102"].job, "build")
            self.assertEqual(by_id["RL102"].step, 1)
            self.assertIn("npm ci", by_id["RL102"].evidence or "")
            self.assertEqual(by_id["RL105"].job, "build")
            self.assertEqual(by_id["RL105"].step, 0)
            self.assertEqual(by_id["RL105"].evidence, "actions/checkout@v4")
            self.assertIsNone(by_id["RL101"].job)
            self.assertIsNone(by_id["RL101"].step)

            score = result.score
            self.assertIsNotNone(score)
            self.assertEqual((score.score, score.grade, score.grade_label), (82, "B", "Solid"))
            self.assertEqual(score.static_score, 82.0)
            self.assertIsNone(score.runtime_score)
            self.assertEqual(
                score.summary,
                "Static hygiene 82/100. Add runtime data with --runtime for the full score.",
            )
            self.assertEqual(
                score.components[0].detail,
                "6 static findings; -18.0 points after per-rule caps",
            )

            again = analyze(root)
            self.assertEqual(
                [finding.to_dict() for finding in result.findings],
                [finding.to_dict() for finding in again.findings],
            )
            self.assertEqual(result.score.to_dict(), again.score.to_dict())

    def test_ignored_rules_are_excluded_from_findings_and_score(self):
        config = Config(ignore_rules=["RL101", "RL102", "RL105"])
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            result = analyze(root, config=config)

            self.assertEqual(
                [finding.rule_id for finding in result.findings],
                ["RL104", "RL110", "RL103"],
            )
            self.assertEqual(result.score.score, 92)
            self.assertEqual(result.score.grade, "A")
            self.assertEqual(result.score.static_score, 92.0)
            self.assertEqual(
                result.score.summary,
                "Static hygiene 92/100. Add runtime data with --runtime for the full score.",
            )
            self.assertEqual(result.config, config)
            self.assertEqual(result.warnings, [])

    def test_ignored_workflows_are_not_analyzed(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW, name="messy.yml")
            write_workflow(root, CLEAN_WORKFLOW, name="clean.yml")

            for pattern in ("messy.yml", ".github/workflows/messy.yml"):
                with self.subTest(pattern=pattern):
                    config = Config(ignore_workflows=[pattern])
                    result = analyze(root, config=config)
                    self.assertEqual(
                        [workflow.path for workflow in result.workflows],
                        [".github/workflows/clean.yml"],
                    )
                    self.assertEqual(result.findings, [])
                    self.assertEqual(result.score.score, 100)
                    self.assertEqual(result.warnings, [])

            all_ignored = analyze(root, config=Config(ignore_workflows=["*.yml"]))
            self.assertEqual(all_ignored.workflows, [])
            self.assertEqual(all_ignored.findings, [])
            self.assertEqual(
                all_ignored.warnings,
                ["No workflow files found under .github/workflows."],
            )

    def test_missing_workflow_directory_is_a_warning(self):
        with _temp_dir() as root:
            result = analyze(root)

            self.assertEqual(result.workflows, [])
            self.assertEqual(result.findings, [])
            self.assertEqual(result.errors, [])
            self.assertEqual(
                result.warnings,
                ["No workflow files found under .github/workflows."],
            )
            self.assertEqual(result.score.score, 100)
            self.assertEqual(result.score.grade, "A")
            self.assertIsNone(result.runtime)

            workflow_dir = root / ".github" / "workflows"
            workflow_dir.mkdir(parents=True)
            (workflow_dir / "README.md").write_text("not a workflow", encoding="utf-8")
            (workflow_dir / "notes.txt").write_text("ignored", encoding="utf-8")
            result_with_non_workflows = analyze(root)
            self.assertEqual(result_with_non_workflows.workflows, [])
            self.assertEqual(
                result_with_non_workflows.warnings,
                ["No workflow files found under .github/workflows."],
            )

    def test_missing_or_non_directory_root_is_an_error(self):
        with _temp_dir() as root:
            missing = root / "does-not-exist"
            plain_file = root / "plain.txt"
            plain_file.write_text("not a directory", encoding="utf-8")

            for target in (missing, plain_file):
                with self.subTest(target=target.name):
                    result = analyze(target)
                    expected_root = str(target.resolve())
                    self.assertEqual(result.root, expected_root)
                    self.assertEqual(result.workflows, [])
                    self.assertEqual(result.findings, [])
                    self.assertEqual(result.warnings, [])
                    self.assertEqual(
                        result.errors,
                        [f"Repository path does not exist or is not a directory: {expected_root}"],
                    )
                    self.assertEqual(result.score.score, 100)
                    self.assertEqual(result.score.static_score, 100.0)
                    self.assertEqual(result.score.grade, "A")
                    self.assertIsNone(result.runtime)

    def test_runtime_summary_is_fetched_with_config_and_merged(self):
        runtime = _runtime_fixture()
        progress = mock.Mock()
        config = Config(
            days=14,
            max_runs=25,
            max_workers=2,
            rates={"linux": 0.01, "windows": 0.02, "macos": 0.1},
            ignore_rules=["RT204"],
            cache_dir=None,
        )
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)

            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary", return_value=runtime
            ) as fetch:
                result = analyze(
                    root,
                    config=config,
                    runtime_repo="octo/messy",
                    token="tok",
                    progress=progress,
                )

            fetch.assert_called_once_with(
                "octo/messy",
                days=14,
                max_runs=25,
                max_workers=2,
                rates=config.rates,
                token="tok",
                cache_dir=None,
                progress=progress,
            )
            self.assertIs(result.runtime, runtime)
            self.assertIsNone(result.runtime_error)
            self.assertEqual(result.errors, [])
            self.assertEqual(result.warnings, ["Rate limited; partial job data."])
            self.assertEqual(
                [finding.rule_id for finding in result.findings],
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
            self.assertEqual(
                [
                    finding.rule_id
                    for finding in result.findings
                    if finding.rule_id.startswith("RT")
                ],
                ["RT201", "RT202", "RT203", "RT206"],
            )
            self.assertEqual(
                result.findings,
                sorted(result.findings, key=finding_sort_key),
            )

            score = result.score
            self.assertEqual((score.score, score.grade, score.grade_label), (71, "C", "Needs attention"))
            self.assertEqual(score.static_score, 82.0)
            self.assertEqual(score.runtime_score, 55.0)
            self.assertEqual(
                score.summary,
                "Static hygiene 82/100 and runtime health 55/100 across 10 completed runs.",
            )
            self.assertEqual([component.key for component in score.components], ["static", "runtime"])
            self.assertEqual(score.components[1].value, 55.0)

            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary", return_value=runtime
            ) as fetch:
                overridden = analyze(
                    root,
                    config=config,
                    runtime_repo="octo/messy",
                    days=7,
                    max_runs=5,
                    max_workers=1,
                    token=None,
                    progress=None,
                )
            fetch.assert_called_once_with(
                "octo/messy",
                days=7,
                max_runs=5,
                max_workers=1,
                rates=config.rates,
                token=None,
                cache_dir=None,
                progress=None,
            )
            self.assertIs(overridden.runtime, runtime)
            self.assertEqual(overridden.score.score, 71)

    def test_runtime_errors_are_non_fatal(self):
        for exc in (GitHubError("rate limited"), ValueError("invalid repository")):
            with self.subTest(exc=type(exc).__name__):
                with _temp_dir() as root:
                    write_workflow(root, MESSY_WORKFLOW)
                    with mock.patch(
                        "runnerledger.analyze.fetch_runtime_summary", side_effect=exc
                    ) as fetch:
                        result = analyze(root, runtime_repo="octo/messy")

                    fetch.assert_called_once()
                    self.assertIsNone(result.runtime)
                    self.assertEqual(result.runtime_error, str(exc))
                    self.assertEqual(result.errors, [f"Runtime analysis skipped: {exc}"])
                    self.assertEqual(result.warnings, [])
                    self.assertEqual(
                        [finding.rule_id for finding in result.findings],
                        MESSY_IDS,
                    )
                    self.assertEqual(result.score.score, 82)
                    self.assertIsNone(result.score.runtime_score)

    def test_result_to_dict_static_schema(self):
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            result = analyze(root)

            data = result_to_dict(result)

            self.assertEqual(
                list(data),
                [
                    "schema_version",
                    "tool",
                    "generated_at",
                    "repository",
                    "config",
                    "summary",
                    "score",
                    "workflows",
                    "findings",
                    "runtime",
                    "runtime_findings",
                    "warnings",
                    "errors",
                ],
            )
            self.assertEqual(data["schema_version"], "1.0")
            self.assertEqual(
                data["tool"],
                {"name": "runnerledger", "version": __version__},
            )
            self.assertEqual(data["generated_at"], result.generated_at)
            self.assertEqual(data["repository"], result.root)
            self.assertEqual(data["config"], result.config.to_dict())
            self.assertEqual(
                data["summary"],
                {
                    "score": 82,
                    "grade": "B",
                    "grade_label": "Solid",
                    "workflows": 1,
                    "findings": 6,
                    "severity_counts": {"medium": 4, "low": 2},
                    "rules": 12,
                    "runtime_available": False,
                    "runtime_complete": False,
                },
            )
            self.assertEqual(data["score"], result.score.to_dict())
            self.assertEqual(
                list(data["score"]),
                [
                    "score",
                    "grade",
                    "grade_label",
                    "static_score",
                    "runtime_score",
                    "components",
                    "summary",
                ],
            )
            self.assertEqual(
                data["score"]["components"],
                [
                    {
                        "key": "static",
                        "label": "Workflow hygiene",
                        "value": 82.0,
                        "maximum": 100.0,
                        "detail": "6 static findings; -18.0 points after per-rule caps",
                    }
                ],
            )
            self.assertEqual(
                data["workflows"],
                [
                    {
                        "path": ".github/workflows/ci.yml",
                        "name": "Messy",
                        "events": ["pull_request", "push"],
                        "jobs": ["build"],
                        "concurrency": False,
                        "permissions_declared": False,
                        "parse_error": None,
                    }
                ],
            )
            self.assertEqual(
                data["findings"],
                [finding.to_dict() for finding in result.findings],
            )
            self.assertEqual(
                set(data["findings"][0]),
                {
                    "rule_id",
                    "severity",
                    "title",
                    "workflow",
                    "message",
                    "suggestion",
                    "job",
                    "step",
                    "evidence",
                    "docs_url",
                    "weight",
                    "category",
                },
            )
            self.assertEqual(data["findings"][0]["rule_id"], "RL101")
            self.assertIsNone(data["runtime"])
            self.assertEqual(data["runtime_findings"], [])
            self.assertEqual(data["warnings"], [])
            self.assertEqual(data["errors"], [])
            self.assertEqual(json.loads(json.dumps(data, ensure_ascii=False)), data)

    def test_result_to_dict_runtime_schema(self):
        runtime = _runtime_fixture()
        config = Config(ignore_rules=["RT204"])
        with _temp_dir() as root:
            write_workflow(root, MESSY_WORKFLOW)
            with mock.patch(
                "runnerledger.analyze.fetch_runtime_summary", return_value=runtime
            ):
                result = analyze(root, config=config, runtime_repo="octo/messy")

            data = result_to_dict(result)

            self.assertEqual(data["runtime"], runtime.to_dict())
            self.assertEqual(list(data["runtime"]), RUNTIME_KEYS)
            expected_runtime_findings = [
                finding.to_dict()
                for finding in runtime_findings(runtime)
                if finding.rule_id not in {"RT204"}
            ]
            self.assertEqual(data["runtime_findings"], expected_runtime_findings)
            self.assertEqual(
                [finding["rule_id"] for finding in data["runtime_findings"]],
                ["RT201", "RT202", "RT203", "RT206"],
            )
            self.assertEqual(
                data["findings"],
                [finding.to_dict() for finding in result.findings],
            )
            self.assertEqual(
                data["summary"],
                {
                    "score": 71,
                    "grade": "C",
                    "grade_label": "Needs attention",
                    "workflows": 1,
                    "findings": 10,
                    "severity_counts": {"high": 1, "medium": 7, "low": 2},
                    "rules": 12,
                    "runtime_available": True,
                    "runtime_complete": True,
                },
            )
            self.assertEqual(data["summary"]["findings"], len(data["findings"]))
            self.assertEqual(data["score"]["runtime_score"], 55.0)
            self.assertEqual(
                data["score"]["summary"],
                "Static hygiene 82/100 and runtime health 55/100 across 10 completed runs.",
            )
            self.assertEqual(
                [component["key"] for component in data["score"]["components"]],
                ["static", "runtime"],
            )
            self.assertEqual(data["warnings"], ["Rate limited; partial job data."])
            self.assertEqual(data["errors"], [])
            self.assertEqual(data["runtime"]["runs_analyzed"], 10)
            self.assertEqual(data["runtime"]["failed_runs"], 4)
            self.assertEqual(data["runtime"]["billable_minutes"], 200.0)
            self.assertEqual(data["runtime"]["by_os"]["linux"], {"minutes": 200.0, "usd": 1.6})
            self.assertEqual(json.loads(json.dumps(data, ensure_ascii=False)), data)

    def test_result_to_dict_without_score(self):
        result = AnalysisResult(
            root="relative/repo",
            generated_at="2026-01-02T03:04:05Z",
            config=Config(),
            workflows=[],
            findings=[],
            runtime=None,
            score=None,
        )

        data = result_to_dict(result)

        self.assertIsNone(data["score"])
        self.assertEqual(
            data["summary"],
            {
                "score": None,
                "grade": None,
                "grade_label": None,
                "workflows": 0,
                "findings": 0,
                "severity_counts": {},
                "rules": 12,
                "runtime_available": False,
                "runtime_complete": False,
            },
        )
        self.assertEqual(data["findings"], [])
        self.assertEqual(data["runtime_findings"], [])
        self.assertEqual(data["warnings"], [])
        self.assertEqual(data["errors"], [])
        self.assertEqual(data["config"], Config().to_dict())


if __name__ == "__main__":
    unittest.main()
