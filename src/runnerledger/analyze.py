"""Orchestration for static and runtime analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .config import Config
from .github import GitHubError
from .models import Finding, Workflow, finding_sort_key
from .rules import RULES, run_rules
from .runtime import RuntimeSummary, fetch_runtime_summary, runtime_findings
from .scoring import ScoreResult, compute_score
from .workflows import load_workflows


@dataclass
class AnalysisResult:
    root: str
    generated_at: str
    config: Config
    workflows: list[Workflow]
    findings: list[Finding]
    runtime: RuntimeSummary | None = None
    score: ScoreResult | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    runtime_error: str | None = None

    @property
    def workflow_count(self) -> int:
        return len(self.workflows)

    @property
    def finding_count(self) -> int:
        return len(self.findings)

    @property
    def rule_count(self) -> int:
        return len(RULES)


def analyze(
    root: Path,
    *,
    config: Config | None = None,
    runtime_repo: str | None = None,
    days: int | None = None,
    max_runs: int | None = None,
    max_workers: int | None = None,
    token: str | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> AnalysisResult:
    """Run static rules and optional runtime analysis for a repository."""

    from datetime import datetime, timezone

    config = config or Config()
    root = root.resolve()
    warnings: list[str] = []
    errors: list[str] = []
    if not root.is_dir():
        errors.append(f"Repository path does not exist or is not a directory: {root}")
        workflows: list[Workflow] = []
    else:
        workflows = load_workflows(root, ignore=config.ignore_workflows)
        if not workflows:
            warnings.append("No workflow files found under .github/workflows.")

    findings = run_rules(workflows, ignore_rules=config.ignore_rules)
    runtime: RuntimeSummary | None = None
    runtime_error: str | None = None
    if runtime_repo:
        try:
            runtime = fetch_runtime_summary(
                runtime_repo,
                days=days if days is not None else config.days,
                max_runs=max_runs if max_runs is not None else config.max_runs,
                max_workers=max_workers if max_workers is not None else config.max_workers,
                rates=config.rates,
                token=token,
                cache_dir=config.cache_dir,
                progress=progress,
            )
            ignored = set(config.ignore_rules)
            findings.extend(
                finding for finding in runtime_findings(runtime) if finding.rule_id not in ignored
            )
            findings = sorted(findings, key=finding_sort_key)
            warnings.extend(runtime.warnings)
        except (GitHubError, ValueError) as exc:
            runtime_error = str(exc)
            errors.append(f"Runtime analysis skipped: {exc}")

    score = compute_score(findings, runtime)
    return AnalysisResult(
        root=str(root),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        config=config,
        workflows=workflows,
        findings=findings,
        runtime=runtime,
        score=score,
        warnings=warnings,
        errors=errors,
        runtime_error=runtime_error,
    )


def result_to_dict(result: AnalysisResult) -> dict[str, Any]:
    """Serialize an analysis result into the stable JSON report schema."""

    from . import __version__
    from .runtime import runtime_findings

    counts: dict[str, int] = {}
    for finding in result.findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return {
        "schema_version": "1.0",
        "tool": {"name": "runnerledger", "version": __version__},
        "generated_at": result.generated_at,
        "repository": result.root,
        "config": result.config.to_dict(),
        "summary": {
            "score": result.score.score if result.score else None,
            "grade": result.score.grade if result.score else None,
            "grade_label": result.score.grade_label if result.score else None,
            "workflows": result.workflow_count,
            "findings": result.finding_count,
            "severity_counts": counts,
            "rules": result.rule_count,
            "runtime_available": result.runtime is not None,
            "runtime_complete": bool(
                result.runtime is not None
                and result.runtime.runs_analyzed > 0
                and not result.runtime.partial
                and result.runtime_error is None
            ),
        },
        "score": result.score.to_dict() if result.score else None,
        "workflows": [
            {
                "path": workflow.path,
                "name": workflow.name,
                "events": workflow.trigger_names,
                "jobs": sorted(workflow.jobs.keys()),
                "concurrency": bool(workflow.concurrency),
                "permissions_declared": workflow.permissions is not None,
                "parse_error": workflow.parse_error,
            }
            for workflow in result.workflows
        ],
        "findings": [finding.to_dict() for finding in result.findings],
        "runtime": result.runtime.to_dict() if result.runtime else None,
        "runtime_findings": (
            [
                finding.to_dict()
                for finding in runtime_findings(result.runtime)
                if finding.rule_id not in set(result.config.ignore_rules)
            ]
            if result.runtime
            else []
        ),
        "warnings": result.warnings,
        "errors": result.errors,
    }
