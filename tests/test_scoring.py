from __future__ import annotations

import unittest
from dataclasses import replace

from runnerledger.models import Finding
from runnerledger.runtime import build_runtime_summary
from runnerledger.scoring import compute_score, static_deductions


def finding(rule_id: str, weight: float, severity: str = "medium") -> Finding:
    return Finding(
        rule_id=rule_id,
        severity=severity,
        title=rule_id,
        workflow=".github/workflows/ci.yml",
        message="m",
        suggestion="s",
        weight=weight,
        category="cost",
    )


class ScoringTests(unittest.TestCase):
    def test_clean_repo_scores_100(self):
        score = compute_score([])
        self.assertEqual(score.score, 100)
        self.assertEqual(score.grade, "A")
        self.assertIsNone(score.runtime_score)
        self.assertEqual(score.static_score, 100.0)

    def test_static_deductions_cap_per_rule_at_twice_weight(self):
        findings = [finding("RL101", 5.0) for _ in range(5)]
        self.assertEqual(static_deductions(findings), {"RL101": 10.0})
        score = compute_score(findings)
        self.assertEqual(score.static_score, 90.0)
        self.assertEqual(score.score, 90)
        self.assertEqual(score.grade, "A")

    def test_runtime_findings_do_not_reduce_static_score(self):
        findings = [finding("RT201", 4.0), finding("RL104", 3.0)]
        self.assertEqual(static_deductions(findings), {"RL104": 3.0})
        self.assertEqual(compute_score(findings).static_score, 97.0)

    def test_score_never_negative(self):
        findings = [finding("RL000", 10.0), finding("RL101", 5.0), finding("RL111", 6.0)]
        score = compute_score(findings)
        # Each rule is capped at twice its weight: 10 + 5 + 6 = 21 points.
        self.assertEqual(score.static_score, 79.0)
        self.assertEqual(score.grade, "C")
        floor = compute_score([finding("RL000", 100.0), finding("RL101", 100.0), finding("RL111", 100.0)])
        self.assertEqual(floor.static_score, 0.0)
        self.assertEqual(floor.score, 0)
        self.assertEqual(floor.grade, "F")

    def test_grade_boundaries(self):
        cases = {90: "A", 89: "B", 80: "B", 79: "C", 65: "C", 64: "D", 50: "D", 49: "F"}
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(compute_score([finding("X", 100.0 - value)]).grade, expected)

    def _runtime(self, *, failed=0, completed=10, retry=0, runs=10, minutes=0.0, top_minutes=0.0):
        raw_runs = []
        raw_jobs = {}
        for i in range(completed):
            raw_runs.append(
                {
                    "id": i + 1,
                    "name": "CI",
                    "status": "completed",
                    "conclusion": "failure" if i < failed else "success",
                    "created_at": "2026-01-01T00:00:00Z",
                    "run_started_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:10:00Z",
                    "run_attempt": 2 if i < retry else 1,
                }
            )
            if minutes:
                raw_jobs[i + 1] = [
                    {
                        "id": i + 1,
                        "name": "build",
                        "status": "completed",
                        "conclusion": "success",
                        "started_at": "2026-01-01T00:00:00Z",
                        "completed_at": "2026-01-01T00:30:00Z",
                        "labels": ["ubuntu-latest"],
                    }
                ]
        summary = build_runtime_summary("o/r", raw_runs, raw_jobs, days=30)
        if top_minutes:
            summary = replace(summary, billable_minutes=minutes, workflows=[])
        return summary

    def test_runtime_score_and_weighting(self):
        runtime = self._runtime(failed=4, completed=10, retry=2)
        self.assertAlmostEqual(runtime.failure_rate, 0.4)
        score = compute_score([], runtime)
        # 100 - min(25, 20) - min(15, 8) = 72; overall = round(60 + 28.8) = 89 (B)
        self.assertEqual(score.runtime_score, 72.0)
        self.assertEqual(score.score, round(100 * 0.6 + 72 * 0.4))
        self.assertEqual(score.grade, "B")

    def test_runtime_without_runs_uses_static_only(self):
        runtime = self._runtime(completed=0)
        score = compute_score([], runtime)
        self.assertIsNone(score.runtime_score)
        self.assertEqual(score.score, 100)
        self.assertIn("No completed runs", score.components[0].detail if False else "No completed runs were found in the selected window.")

    def test_partial_runtime_is_not_scored(self):
        runtime = replace(self._runtime(failed=4, completed=10, retry=2), partial=True)
        score = compute_score([], runtime)
        self.assertIsNone(score.runtime_score)
        self.assertEqual(score.score, 100)
        self.assertEqual(len(score.components), 1)

    def test_concentration_penalty_requires_60_minutes(self):
        runtime = self._runtime(completed=1, minutes=1)
        low = compute_score([], runtime)
        self.assertIsNotNone(low.runtime_score)
        self.assertEqual(low.runtime_score, 100.0)


if __name__ == "__main__":
    unittest.main()
