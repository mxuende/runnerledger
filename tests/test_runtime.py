from __future__ import annotations

import unittest
from dataclasses import replace
from unittest import mock

from runnerledger.runtime import (
    RuntimeSummary,
    build_runtime_summary,
    classify_runner_os,
    fetch_runtime_summary,
    parse_timestamp,
    percentile,
    runtime_findings,
)


def raw_run(i=1, *, status="completed", conclusion="success", attempt=1, minutes=10, name="CI"):
    return {
        "id": i,
        "name": name,
        "event": "push",
        "status": status,
        "conclusion": conclusion,
        "created_at": "2026-01-01T00:00:00Z",
        "run_started_at": "2026-01-01T00:00:00Z",
        "updated_at": f"2026-01-01T00:{minutes:02d}:00Z",
        "run_attempt": attempt,
        "head_branch": "main",
        "html_url": "https://example.invalid/run",
    }


def raw_job(i=1, *, name="build", minutes=10, labels=("ubuntu-latest",), conclusion="success"):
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


class RuntimeTests(unittest.TestCase):
    def test_parse_timestamp_and_percentile(self):
        self.assertIsNotNone(parse_timestamp("2026-01-01T00:00:00Z"))
        self.assertIsNone(parse_timestamp("not a date"))
        self.assertEqual(percentile([], 50), 0.0)
        self.assertEqual(percentile([10], 95), 10.0)
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)

    def test_classify_runner_os(self):
        self.assertEqual(classify_runner_os(["macOS-latest"]), "macos")
        self.assertEqual(classify_runner_os(["windows-2022"]), "windows")
        self.assertEqual(classify_runner_os(["self-hosted", "linux"]), "linux")
        self.assertEqual(classify_runner_os([]), "linux")

    def test_empty_summary(self):
        summary = build_runtime_summary("o/r", [], {})
        self.assertEqual(summary.runs_analyzed, 0)
        self.assertEqual(summary.failure_rate, 0.0)
        self.assertEqual(summary.billable_minutes, 0.0)
        self.assertEqual(runtime_findings(summary), [])

    def test_aggregation_billable_rounding_and_os(self):
        runs = [raw_run(1, minutes=10), raw_run(2, minutes=10)]
        jobs = {
            1: [
                raw_job(1, minutes=10, labels=("ubuntu-latest",)),
                raw_job(2, name="win", minutes=10, labels=("windows-latest",)),
            ],
            2: [
                raw_job(3, name="mac", minutes=10, labels=("macos-14",)),
            ],
        }
        summary = build_runtime_summary("o/r", runs, jobs)
        self.assertEqual(summary.runs_analyzed, 2)
        self.assertEqual(summary.jobs_analyzed, 3)
        self.assertEqual(summary.billable_minutes, 30.0)
        self.assertAlmostEqual(summary.billable_usd, 0.08 + 0.16 + 0.8, places=4)
        self.assertEqual(summary.by_os["linux"]["minutes"], 10.0)
        self.assertEqual(summary.by_os["windows"]["minutes"], 10.0)
        self.assertEqual(summary.by_os["macos"]["minutes"], 10.0)
        self.assertEqual(summary.median_duration_seconds, 600.0)
        self.assertEqual([w.workflow_name for w in summary.workflows], ["CI"])

    def test_failed_and_retry_counts(self):
        runs = [
            raw_run(1, conclusion="failure", attempt=2),
            raw_run(2, conclusion="cancelled"),
            raw_run(3, conclusion="timed_out", attempt=3),
            raw_run(4, status="in_progress", conclusion=""),
        ]
        jobs = {1: [raw_job(1, conclusion="failure")], 3: [raw_job(2, conclusion="failure")]}
        summary = build_runtime_summary("o/r", runs, jobs)
        self.assertEqual(summary.runs_analyzed, 4)
        self.assertEqual(summary.completed_runs, 3)
        self.assertEqual(summary.failed_runs, 2)
        self.assertEqual(summary.cancelled_runs, 1)
        self.assertEqual(summary.retry_runs, 2)
        self.assertEqual(summary.rerun_attempts, 3)
        self.assertEqual(summary.failed_jobs, 2)
        self.assertAlmostEqual(summary.failure_rate, 2 / 3)

    def test_skipped_and_running_jobs_ignored(self):
        runs = [raw_run(1)]
        jobs = {
            1: [
                raw_job(1, conclusion="skipped"),
                {**raw_job(2), "status": "in_progress"},
                raw_job(3),
            ]
        }
        summary = build_runtime_summary("o/r", runs, jobs)
        self.assertEqual(summary.jobs_analyzed, 1)

    def test_rt201_failure_rate(self):
        runs = [raw_run(i, conclusion="failure" if i <= 2 else "success") for i in range(1, 11)]
        findings = runtime_findings(build_runtime_summary("o/r", runs, {}))
        rt201 = [f for f in findings if f.rule_id == "RT201"]
        self.assertEqual(len(rt201), 1)
        self.assertEqual(rt201[0].severity, "medium")
        self.assertEqual(rt201[0].weight, 4)

    def test_rt202_retry_churn(self):
        runs = [raw_run(i, attempt=2 if i <= 3 else 1) for i in range(1, 21)]
        findings = runtime_findings(build_runtime_summary("o/r", runs, {}))
        self.assertIn("RT202", [f.rule_id for f in findings])

    def test_rt202_does_not_claim_exact_doubling(self):
        runs = [raw_run(i, attempt=2 if i <= 3 else 1) for i in range(1, 21)]
        findings = runtime_findings(build_runtime_summary("o/r", runs, {}))
        rt202 = [f for f in findings if f.rule_id == "RT202"][0]
        self.assertNotIn("doubles", rt202.message)
        self.assertIn("latest attempt", rt202.evidence)

    def test_fetch_marks_partial_when_a_job_request_fails(self):
        class FakeClient:
            def list_workflow_runs(self, owner, repo, **kwargs):
                return [raw_run(1), raw_run(2)]

            def list_workflow_jobs(self, owner, repo, run_id):
                if run_id == 2:
                    raise RuntimeError("temporary failure")
                return [raw_job(1)]

        summary = fetch_runtime_summary("o/r", client=FakeClient(), cache_dir=None)
        self.assertTrue(summary.partial)
        self.assertEqual(summary.jobs_analyzed, 1)
        self.assertTrue(any("run 2" in warning for warning in summary.warnings))

    def test_rt203_workflow_concentration(self):
        runs = [raw_run(i, name="CI" if i <= 3 else "Other") for i in range(1, 6)]
        jobs = {i: [raw_job(i, minutes=30)] for i in range(1, 6)}
        summary = build_runtime_summary("o/r", runs, jobs)
        self.assertEqual(summary.billable_minutes, 150.0)
        findings = runtime_findings(summary)
        rt203 = [f for f in findings if f.rule_id == "RT203"]
        self.assertEqual(len(rt203), 1)
        self.assertEqual(rt203[0].severity, "medium")

    def test_rt204_rt205_rt206(self):
        # 31-minute runs cross the RT205 p95 threshold (30 minutes).
        runs = [raw_run(i, minutes=31, conclusion="failure" if i <= 2 else "success") for i in range(1, 6)]
        jobs = {i: [raw_job(i, minutes=31, conclusion="failure" if i <= 2 else "success")] for i in range(1, 6)}
        summary = build_runtime_summary("o/r", runs, jobs)
        ids = [f.rule_id for f in runtime_findings(summary)]
        self.assertIn("RT204", ids)
        self.assertIn("RT205", ids)
        self.assertIn("RT206", ids)

    def test_runtime_finding_sorting(self):
        runs = [raw_run(i, conclusion="failure", attempt=2) for i in range(1, 11)]
        findings = runtime_findings(build_runtime_summary("o/r", runs, {}))
        self.assertEqual(findings, sorted(findings, key=lambda f: (-{"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}[f.severity], f.rule_id, f.workflow, f.job or "", f.step if f.step is not None else -1)))


if __name__ == "__main__":
    unittest.main()
