"""Runtime analysis for GitHub Actions workflow runs and jobs.

The GitHub REST API exposes completed jobs with started/completed timestamps,
labels and conclusions. RunnerLedger turns that into transparent, estimated
billable minutes and cost using standard GitHub-hosted runner rates.
"""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .models import Finding, finding_sort_key

DOCS_BASE = "https://github.com/mxuende/runnerledger/blob/main/docs/rules.md"
RUNTIME_DOCS_BASE = DOCS_BASE

DEFAULT_RATES: dict[str, float] = {"linux": 0.008, "windows": 0.016, "macos": 0.08}
FAILED_CONCLUSIONS = {"failure", "timed_out", "startup_failure", "action_required"}
CANCELLED_CONCLUSIONS = {"cancelled", "stale"}


def parse_timestamp(value: Any) -> datetime | None:
    """Parse an ISO-8601 GitHub timestamp into an aware UTC datetime."""

    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def percentile(values: list[float], p: float) -> float:
    """Linear-interpolated percentile (0-100). Returns 0 for an empty list."""

    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = max(0.0, min(100.0, p)) / 100.0 * (len(ordered) - 1)
    lower = int(math.floor(rank))
    upper = int(math.ceil(rank))
    if lower == upper:
        return float(ordered[lower])
    fraction = rank - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction)


def classify_runner_os(labels: Any) -> str:
    """Infer the runner OS from job labels."""

    if isinstance(labels, str):
        labels = [labels]
    if not isinstance(labels, list):
        return "linux"
    normalized = [str(label).lower() for label in labels]
    for label in normalized:
        if "macos" in label or label.startswith("mac"):
            return "macos"
    for label in normalized:
        if "windows" in label:
            return "windows"
    return "linux"


@dataclass
class RunRecord:
    id: int
    workflow_name: str
    event: str
    status: str
    conclusion: str
    created_at: datetime | None
    run_started_at: datetime | None
    updated_at: datetime | None
    run_attempt: int
    head_branch: str | None
    html_url: str | None
    duration_seconds: float

    @property
    def is_failed(self) -> bool:
        return self.status == "completed" and self.conclusion in FAILED_CONCLUSIONS

    @property
    def is_cancelled(self) -> bool:
        return self.status == "completed" and self.conclusion in CANCELLED_CONCLUSIONS


@dataclass
class JobRecord:
    id: int
    run_id: int
    workflow_name: str
    name: str
    conclusion: str
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: float
    runner_name: str | None
    labels: list[str]
    os_name: str
    html_url: str | None
    billable_minutes: float
    billable_usd: float

    @property
    def is_failed(self) -> bool:
        return self.conclusion in FAILED_CONCLUSIONS


@dataclass
class WorkflowRuntimeSummary:
    workflow_name: str
    runs: int
    completed_runs: int
    failed_runs: int
    cancelled_runs: int
    retry_runs: int
    billable_minutes: float
    billable_usd: float
    median_duration_seconds: float
    p95_duration_seconds: float
    failure_rate: float


@dataclass
class JobRuntimeSummary:
    workflow_name: str
    name: str
    jobs: int
    failed_jobs: int
    billable_minutes: float
    billable_usd: float
    median_duration_seconds: float
    p95_duration_seconds: float
    failure_rate: float
    labels: list[str] = field(default_factory=list)
    os_name: str = "linux"


@dataclass
class RuntimeSummary:
    repo: str
    window_days: int
    generated_at: str
    runs_analyzed: int
    completed_runs: int
    failed_runs: int
    cancelled_runs: int
    retry_runs: int
    rerun_attempts: int
    jobs_analyzed: int
    failed_jobs: int
    billable_minutes: float
    billable_usd: float
    failed_billable_minutes: float
    failed_billable_usd: float
    by_os: dict[str, dict[str, float]]
    median_duration_seconds: float
    p95_duration_seconds: float
    failure_rate: float
    workflows: list[WorkflowRuntimeSummary] = field(default_factory=list)
    jobs: list[JobRuntimeSummary] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    partial: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _merged_rates(rates: dict[str, float] | None) -> dict[str, float]:
    merged = dict(DEFAULT_RATES)
    if rates:
        for key in ("linux", "windows", "macos"):
            if key in rates and isinstance(rates[key], (int, float)) and not isinstance(rates[key], bool):
                merged[key] = max(0.0, float(rates[key]))
    return merged


def _run_record(raw: dict[str, Any]) -> RunRecord:
    created = parse_timestamp(raw.get("created_at"))
    started = parse_timestamp(raw.get("run_started_at")) or created
    updated = parse_timestamp(raw.get("updated_at"))
    duration = 0.0
    if started is not None and updated is not None:
        duration = max(0.0, (updated - started).total_seconds())
    try:
        run_id = int(raw.get("id") or 0)
    except (TypeError, ValueError):
        run_id = 0
    try:
        attempt = max(1, int(raw.get("run_attempt") or 1))
    except (TypeError, ValueError):
        attempt = 1
    return RunRecord(
        id=run_id,
        workflow_name=str(raw.get("name") or raw.get("workflow_name") or "unknown workflow"),
        event=str(raw.get("event") or ""),
        status=str(raw.get("status") or ""),
        conclusion=str(raw.get("conclusion") or ""),
        created_at=created,
        run_started_at=started,
        updated_at=updated,
        run_attempt=attempt,
        head_branch=raw.get("head_branch"),
        html_url=raw.get("html_url"),
        duration_seconds=duration,
    )


def _job_record(
    raw: dict[str, Any],
    *,
    run_id: int,
    workflow_name: str,
    rate: dict[str, float],
) -> JobRecord | None:
    if str(raw.get("status") or "") != "completed":
        return None
    conclusion = str(raw.get("conclusion") or "")
    if conclusion == "skipped":
        return None
    started = parse_timestamp(raw.get("started_at"))
    completed = parse_timestamp(raw.get("completed_at"))
    duration = 0.0
    if started is not None and completed is not None:
        duration = max(0.0, (completed - started).total_seconds())
    labels_raw = raw.get("labels")
    labels = [str(label) for label in labels_raw] if isinstance(labels_raw, list) else []
    os_name = classify_runner_os(labels)
    billable_minutes = float(max(1, math.ceil(duration / 60.0))) if duration > 0 else 1.0
    billable_usd = round(billable_minutes * rate.get(os_name, DEFAULT_RATES["linux"]), 4)
    try:
        job_id = int(raw.get("id") or 0)
    except (TypeError, ValueError):
        job_id = 0
    return JobRecord(
        id=job_id,
        run_id=run_id,
        workflow_name=workflow_name,
        name=str(raw.get("name") or "unnamed job"),
        conclusion=conclusion,
        started_at=started,
        completed_at=completed,
        duration_seconds=duration,
        runner_name=raw.get("runner_name"),
        labels=labels,
        os_name=os_name,
        html_url=raw.get("html_url"),
        billable_minutes=billable_minutes,
        billable_usd=billable_usd,
    )


def build_runtime_summary(
    repo: str,
    raw_runs: list[dict[str, Any]],
    raw_jobs_by_run: dict[int, list[dict[str, Any]]],
    *,
    days: int = 30,
    rates: dict[str, float] | None = None,
    warnings: list[str] | None = None,
    partial: bool = False,
) -> RuntimeSummary:
    """Aggregate raw GitHub API runs/jobs into a deterministic summary."""

    rate = _merged_rates(rates)
    runs = [_run_record(raw) for raw in raw_runs if isinstance(raw, dict)]
    completed = [run for run in runs if run.status == "completed"]
    failed = [run for run in completed if run.is_failed]
    cancelled = [run for run in completed if run.is_cancelled]

    jobs: list[JobRecord] = []
    for run in runs:
        for raw_job in raw_jobs_by_run.get(run.id, []) or []:
            if not isinstance(raw_job, dict):
                continue
            record = _job_record(raw_job, run_id=run.id, workflow_name=run.workflow_name, rate=rate)
            if record is not None:
                jobs.append(record)

    by_os: dict[str, dict[str, float]] = {
        "linux": {"minutes": 0.0, "usd": 0.0},
        "windows": {"minutes": 0.0, "usd": 0.0},
        "macos": {"minutes": 0.0, "usd": 0.0},
    }
    for job in jobs:
        bucket = by_os.setdefault(job.os_name, {"minutes": 0.0, "usd": 0.0})
        bucket["minutes"] += job.billable_minutes
        bucket["usd"] += job.billable_usd
    for bucket in by_os.values():
        bucket["minutes"] = round(bucket["minutes"], 2)
        bucket["usd"] = round(bucket["usd"], 4)

    failed_jobs = [job for job in jobs if job.is_failed]
    total_minutes = sum(job.billable_minutes for job in jobs)
    total_usd = sum(job.billable_usd for job in jobs)
    failed_minutes = sum(job.billable_minutes for job in failed_jobs)
    failed_usd = sum(job.billable_usd for job in failed_jobs)

    durations = [run.duration_seconds for run in completed]
    retry_runs = sum(1 for run in runs if run.run_attempt > 1)
    rerun_attempts = sum(max(0, run.run_attempt - 1) for run in runs)

    # Per-workflow aggregation: run statistics from completed runs, cost from jobs.
    workflow_names = {run.workflow_name for run in runs}
    workflow_rows: list[WorkflowRuntimeSummary] = []
    for name in workflow_names:
        wf_runs = [run for run in runs if run.workflow_name == name]
        wf_completed = [run for run in wf_runs if run.status == "completed"]
        wf_failed = [run for run in wf_completed if run.is_failed]
        wf_cancelled = [run for run in wf_completed if run.is_cancelled]
        wf_durations = [run.duration_seconds for run in wf_completed]
        wf_jobs = [job for job in jobs if job.workflow_name == name]
        wf_minutes = sum(job.billable_minutes for job in wf_jobs)
        wf_usd = sum(job.billable_usd for job in wf_jobs)
        workflow_rows.append(
            WorkflowRuntimeSummary(
                workflow_name=name,
                runs=len(wf_runs),
                completed_runs=len(wf_completed),
                failed_runs=len(wf_failed),
                cancelled_runs=len(wf_cancelled),
                retry_runs=sum(1 for run in wf_runs if run.run_attempt > 1),
                billable_minutes=round(wf_minutes, 2),
                billable_usd=round(wf_usd, 4),
                median_duration_seconds=round(percentile(wf_durations, 50), 2),
                p95_duration_seconds=round(percentile(wf_durations, 95), 2),
                failure_rate=(len(wf_failed) / len(wf_completed)) if wf_completed else 0.0,
            )
        )
    workflow_rows.sort(key=lambda row: (-row.billable_minutes, -row.runs, row.workflow_name))

    # Per-job aggregation keyed by workflow + job name.
    grouped: dict[tuple[str, str], list[JobRecord]] = {}
    for job in jobs:
        grouped.setdefault((job.workflow_name, job.name), []).append(job)
    job_rows: list[JobRuntimeSummary] = []
    for (workflow_name, name), group in grouped.items():
        group_failed = [job for job in group if job.is_failed]
        group_durations = [job.duration_seconds for job in group]
        job_rows.append(
            JobRuntimeSummary(
                workflow_name=workflow_name,
                name=name,
                jobs=len(group),
                failed_jobs=len(group_failed),
                billable_minutes=round(sum(job.billable_minutes for job in group), 2),
                billable_usd=round(sum(job.billable_usd for job in group), 4),
                median_duration_seconds=round(percentile(group_durations, 50), 2),
                p95_duration_seconds=round(percentile(group_durations, 95), 2),
                failure_rate=(len(group_failed) / len(group)) if group else 0.0,
                labels=sorted(set(group[-1].labels)),
                os_name=group[-1].os_name,
            )
        )
    job_rows.sort(key=lambda row: (-row.billable_minutes, -row.jobs, row.workflow_name, row.name))

    return RuntimeSummary(
        repo=repo,
        window_days=days,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        runs_analyzed=len(runs),
        completed_runs=len(completed),
        failed_runs=len(failed),
        cancelled_runs=len(cancelled),
        retry_runs=retry_runs,
        rerun_attempts=rerun_attempts,
        jobs_analyzed=len(jobs),
        failed_jobs=len(failed_jobs),
        billable_minutes=round(total_minutes, 2),
        billable_usd=round(total_usd, 4),
        failed_billable_minutes=round(failed_minutes, 2),
        failed_billable_usd=round(failed_usd, 4),
        by_os=by_os,
        median_duration_seconds=round(percentile(durations, 50), 2),
        p95_duration_seconds=round(percentile(durations, 95), 2),
        failure_rate=(len(failed) / len(completed)) if completed else 0.0,
        workflows=workflow_rows,
        jobs=job_rows,
        warnings=list(warnings or []),
        partial=partial,
    )


def fetch_runtime_summary(
    repo: str,
    *,
    days: int = 30,
    max_runs: int = 100,
    max_workers: int = 4,
    rates: dict[str, float] | None = None,
    token: str | None = None,
    cache_dir: str | Path | None = ".runnerledger/cache",
    client: Any | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> RuntimeSummary:
    """Fetch runs and jobs from GitHub and aggregate them."""

    from .github import GitHubClient, GitHubError, parse_repo

    owner, name = parse_repo(repo)
    cache_path = Path(cache_dir) if cache_dir else None
    if client is None:
        client = GitHubClient(token=token, cache_dir=cache_path)
    raw_runs = client.list_workflow_runs(owner, name, days=days, max_runs=max_runs)
    run_records = [_run_record(raw) for raw in raw_runs if isinstance(raw, dict)]
    raw_jobs_by_run: dict[int, list[dict[str, Any]]] = {}
    warnings: list[str] = []
    partial = False
    total = len(run_records)
    workers = max(1, min(16, int(max_workers or 1)))
    done = 0

    def fetch_jobs(run: RunRecord) -> list[dict[str, Any]]:
        return client.list_workflow_jobs(owner, name, run.id)

    if run_records:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {executor.submit(fetch_jobs, run): run for run in run_records}
            for future in as_completed(futures):
                run = futures[future]
                try:
                    raw_jobs_by_run[run.id] = future.result()
                except GitHubError as exc:
                    warnings.append(f"Could not fetch jobs for run {run.id}: {exc}")
                    raw_jobs_by_run[run.id] = []
                    partial = True
                except Exception as exc:  # noqa: BLE001 - one bad run must not abort the audit
                    warnings.append(f"Unexpected error fetching jobs for run {run.id}: {exc}")
                    raw_jobs_by_run[run.id] = []
                    partial = True
                done += 1
                if progress is not None:
                    progress(done, total)
    elif progress is not None:
        progress(0, 0)

    return build_runtime_summary(
        f"{owner}/{name}",
        raw_runs,
        raw_jobs_by_run,
        days=days,
        rates=rates,
        warnings=warnings,
        partial=partial,
    )


def runtime_findings(summary: RuntimeSummary) -> list[Finding]:
    """Turn a runtime summary into actionable findings."""

    findings: list[Finding] = []
    completed = summary.completed_runs

    if completed >= 10 and summary.failure_rate >= 0.20:
        high = summary.failure_rate >= 0.35
        findings.append(
            Finding(
                rule_id="RT201",
                severity="high" if high else "medium",
                title="Workflow failure rate is high",
                workflow="(runtime)",
                message=(
                    f"{summary.failed_runs} of {completed} completed runs failed "
                    f"({summary.failure_rate:.1%}), consuming {summary.failed_billable_minutes:,.0f} billable minutes "
                    f"(${summary.failed_billable_usd:,.2f})."
                ),
                suggestion=(
                    "Triage the top failing workflows first; fix flaky steps or add a pre-flight check "
                    "so failures are caught before expensive jobs start."
                ),
                evidence=f"{summary.failed_runs}/{completed} completed runs failed in the last {summary.window_days} days.",
                docs_url=f"{RUNTIME_DOCS_BASE}#rt201",
                weight=4,
                category="runtime",
            )
        )

    if summary.retry_runs >= 3 and summary.runs_analyzed > 0 and summary.retry_runs / summary.runs_analyzed >= 0.05:
        findings.append(
            Finding(
                rule_id="RT202",
                severity="medium",
                title="Frequent manual re-runs",
                workflow="(runtime)",
                message=(
                    f"{summary.retry_runs} of {summary.runs_analyzed} runs are re-run attempts "
                    f"({summary.rerun_attempts} extra attempts), adding rerun overhead and delaying feedback."
                ),
                suggestion=(
                    "Identify which jobs trigger re-runs, then fix flaky dependencies, add retries inside "
                    "the step that actually fails, or split slow jobs so a failure does not rerun everything."
                ),
                evidence=(
                    f"run_attempt > 1 on {summary.retry_runs} runs; {summary.rerun_attempts} extra attempts. "
                    "Job metrics cover the latest attempt of each run."
                ),
                docs_url=f"{RUNTIME_DOCS_BASE}#rt202",
                weight=3,
                category="runtime",
            )
        )

    if summary.workflows and summary.billable_minutes >= 60:
        top = summary.workflows[0]
        share = top.billable_minutes / summary.billable_minutes if summary.billable_minutes else 0.0
        if share >= 0.40:
            findings.append(
                Finding(
                    rule_id="RT203",
                    severity="medium" if share >= 0.60 else "low",
                    title="One workflow dominates CI spend",
                    workflow=top.workflow_name,
                    message=(
                        f"'{top.workflow_name}' accounts for {share:.0%} of billable minutes "
                        f"({top.billable_minutes:,.0f} of {summary.billable_minutes:,.0f} min, ${top.billable_usd:,.2f})."
                    ),
                    suggestion=(
                        "Add path filters or concurrency cancellation to this workflow first; splitting its "
                        "slowest jobs and caching dependencies usually yields the largest savings here."
                    ),
                    evidence=f"{top.runs} runs · {top.billable_minutes:,.1f} min · ${top.billable_usd:,.2f} · {top.failure_rate:.0%} failed.",
                    docs_url=f"{RUNTIME_DOCS_BASE}#rt203",
                    weight=2,
                    category="runtime",
                )
            )

    if summary.jobs and summary.billable_minutes > 0:
        top_job = summary.jobs[0]
        job_share = top_job.billable_minutes / summary.billable_minutes
        if job_share >= 0.25 and top_job.billable_minutes >= 30:
            findings.append(
                Finding(
                    rule_id="RT204",
                    severity="low",
                    title="One job dominates billable minutes",
                    workflow=top_job.workflow_name,
                    job=top_job.name,
                    message=(
                        f"Job '{top_job.name}' uses {job_share:.0%} of billable minutes "
                        f"({top_job.billable_minutes:,.0f} min, ${top_job.billable_usd:,.2f}) across {top_job.jobs} executions."
                    ),
                    suggestion=(
                        "Look at this job's dependency install and test steps. Sharding tests, caching package "
                        "managers, or moving slow platform-specific jobs to a scheduled workflow can cut cost."
                    ),
                    evidence=f"median {top_job.median_duration_seconds:.0f}s · p95 {top_job.p95_duration_seconds:.0f}s · {top_job.os_name}.",
                    docs_url=f"{RUNTIME_DOCS_BASE}#rt204",
                    weight=1,
                    category="runtime",
                )
            )

    if completed >= 5:
        slow = [wf for wf in summary.workflows if wf.completed_runs > 0 and wf.p95_duration_seconds >= 1800]
        slow.sort(key=lambda wf: -wf.p95_duration_seconds)
        for wf in slow[:3]:
            findings.append(
                Finding(
                    rule_id="RT205",
                    severity="medium",
                    title="Workflow p95 duration exceeds 30 minutes",
                    workflow=wf.workflow_name,
                    message=(
                        f"'{wf.workflow_name}' has a p95 run duration of {wf.p95_duration_seconds / 60:.1f} minutes "
                        f"(median {wf.median_duration_seconds / 60:.1f} min) over {wf.completed_runs} completed runs."
                    ),
                    suggestion=(
                        "Find the slowest job in this workflow and split it, add caching, or reduce the matrix. "
                        "Long runs delay feedback and make concurrency cancellations less effective."
                    ),
                    evidence=f"p95 {wf.p95_duration_seconds:.0f}s · median {wf.median_duration_seconds:.0f}s · {wf.completed_runs} runs.",
                    docs_url=f"{RUNTIME_DOCS_BASE}#rt205",
                    weight=2,
                    category="runtime",
                )
            )

    if summary.billable_minutes >= 30:
        failed_share = summary.failed_billable_minutes / summary.billable_minutes
        if failed_share >= 0.15 and summary.failed_billable_minutes >= 30:
            findings.append(
                Finding(
                    rule_id="RT206",
                    severity="medium",
                    title="Failed jobs consume a large share of billable minutes",
                    workflow="(runtime)",
                    message=(
                        f"Failed jobs account for {failed_share:.0%} of billable minutes "
                        f"({summary.failed_billable_minutes:,.0f} min, ${summary.failed_billable_usd:,.2f})."
                    ),
                    suggestion=(
                        "Move fast lint or unit-test jobs ahead of expensive build jobs, and use `needs` "
                        "so a cheap failure stops the pipeline before the expensive work runs."
                    ),
                    evidence=f"${summary.failed_billable_usd:,.2f} of ${summary.billable_usd:,.2f} spent on failed jobs.",
                    docs_url=f"{RUNTIME_DOCS_BASE}#rt206",
                    weight=3,
                    category="runtime",
                )
            )

    findings.sort(key=finding_sort_key)
    return findings
