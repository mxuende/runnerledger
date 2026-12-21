"""Transparent CI health scoring for RunnerLedger."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .models import Finding
from .runtime import RuntimeSummary

STATIC_WEIGHT = 0.6
RUNTIME_WEIGHT = 0.4


@dataclass
class ScoreComponent:
    key: str
    label: str
    value: float
    maximum: float
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScoreResult:
    score: int
    grade: str
    grade_label: str
    static_score: float
    runtime_score: float | None
    components: list[ScoreComponent] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "grade": self.grade,
            "grade_label": self.grade_label,
            "static_score": self.static_score,
            "runtime_score": self.runtime_score,
            "components": [component.to_dict() for component in self.components],
            "summary": self.summary,
        }


def _grade(score: int) -> tuple[str, str]:
    if score >= 90:
        return "A", "Healthy"
    if score >= 80:
        return "B", "Solid"
    if score >= 65:
        return "C", "Needs attention"
    if score >= 50:
        return "D", "At risk"
    return "F", "Critical"


def static_deductions(findings: list[Finding]) -> dict[str, float]:
    """Deduct per-rule totals capped at twice the rule weight.

    Capping keeps a large monorepo with the same issue in 30 workflows from
    being scored as if it had 30 unrelated problems.
    """

    totals: dict[str, float] = {}
    weights: dict[str, float] = {}
    for finding in findings:
        if finding.rule_id.startswith("RT"):
            continue
        totals[finding.rule_id] = totals.get(finding.rule_id, 0.0) + finding.weight
        weights[finding.rule_id] = finding.weight
    return {
        rule_id: min(total, weights[rule_id] * 2)
        for rule_id, total in totals.items()
    }


def compute_score(
    findings: list[Finding],
    runtime: RuntimeSummary | None = None,
) -> ScoreResult:
    """Compute a 0-100 maintainer health score with a clear explanation."""

    deductions = static_deductions(findings)
    static_score = round(max(0.0, 100.0 - sum(deductions.values())), 1)
    components = [
        ScoreComponent(
            key="static",
            label="Workflow hygiene",
            value=static_score,
            maximum=100.0,
            detail=(
                f"{len([f for f in findings if not f.rule_id.startswith('RT')])} static findings; "
                f"-{sum(deductions.values()):.1f} points after per-rule caps"
            ),
        )
    ]

    runtime_score: float | None = None
    runtime_detail = "Runtime data was not requested."
    if runtime is not None and runtime.runs_analyzed > 0 and not runtime.partial:
        failure_penalty = min(25.0, runtime.failure_rate * 50.0)
        retry_ratio = runtime.retry_runs / max(1, runtime.runs_analyzed)
        retry_penalty = min(15.0, retry_ratio * 40.0)
        concentration = 0.0
        if runtime.workflows and runtime.billable_minutes >= 60:
            concentration = runtime.workflows[0].billable_minutes / runtime.billable_minutes
        concentration_penalty = min(10.0, max(0.0, concentration - 0.4) * 25.0)
        runtime_score = round(
            max(0.0, 100.0 - failure_penalty - retry_penalty - concentration_penalty), 1
        )
        runtime_detail = (
            f"failure {runtime.failure_rate:.0%} (-{failure_penalty:.1f}), "
            f"retries {retry_ratio:.0%} (-{retry_penalty:.1f}), "
            f"top-workflow share {concentration:.0%} (-{concentration_penalty:.1f})"
        )
        components.append(
            ScoreComponent(
                key="runtime",
                label="Runtime health",
                value=runtime_score,
                maximum=100.0,
                detail=runtime_detail,
            )
        )
    elif runtime is not None and runtime.partial:
        runtime_detail = "Runtime job data was incomplete; runtime health was not scored."
    elif runtime is not None:
        runtime_detail = "No completed runs were found in the selected window."

    if runtime_score is not None:
        overall = round(static_score * STATIC_WEIGHT + runtime_score * RUNTIME_WEIGHT)
        summary = (
            f"Static hygiene {static_score:.0f}/100 and runtime health {runtime_score:.0f}/100 "
            f"across {runtime.completed_runs} completed runs."
        )
    else:
        overall = round(static_score)
        summary = f"Static hygiene {static_score:.0f}/100. Add runtime data with --runtime for the full score."
    overall = max(0, min(100, overall))
    grade, label = _grade(overall)
    return ScoreResult(
        score=overall,
        grade=grade,
        grade_label=label,
        static_score=static_score,
        runtime_score=runtime_score,
        components=components,
        summary=summary,
    )
