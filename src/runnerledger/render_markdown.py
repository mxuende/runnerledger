"""Markdown renderer for RunnerLedger reports (PR comments, docs, issues)."""

from __future__ import annotations

from . import __version__
from .analyze import AnalysisResult
from .models import Finding
from .sanitize import clean_text

SEVERITY_EMOJI = {
    "critical": "🔴",
    "high": "🟠",
    "medium": "🟡",
    "low": "🔵",
    "info": "⚪",
}


def _cell(value: object) -> str:
    return clean_text(value).replace("|", "\\|")


def _code(value: object) -> str:
    text = clean_text(value)
    return "`" + text.replace("`", "'") + "`"


def _inline(value: object) -> str:
    text = clean_text(value)
    for char in ("\\", "<", ">", "[", "]"):
        text = text.replace(char, "\\" + char)
    return text


def _duration(seconds: float) -> str:
    if seconds <= 0:
        return "—"
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


def _finding_block(finding: Finding) -> list[str]:
    emoji = SEVERITY_EMOJI.get(finding.severity, "•")
    lines = [f"### {emoji} {finding.severity.upper()} · {finding.rule_id} — {finding.title}", ""]
    location = _code(finding.workflow)
    if finding.job:
        location += f" › job {_code(finding.job)}"
    if finding.step is not None:
        location += f" › step {finding.step}"
    lines.append(f"- **Location:** {location}")
    lines.append(f"- **Message:** {_inline(finding.message)}")
    lines.append(f"- **Suggested fix:** {_inline(finding.suggestion)}")
    if finding.evidence:
        evidence = clean_text(finding.evidence)
        if len(evidence) > 240:
            evidence = evidence[:239] + "…"
        lines.append(f"- **Evidence:** {_code(evidence)}")
    if finding.docs_url:
        lines.append(f"- **Rule docs:** [view documentation]({finding.docs_url})")
    lines.append("")
    return lines


def render_markdown(result: AnalysisResult) -> str:
    """Render an analysis result as a standalone Markdown report."""

    score = result.score
    if score is None:
        raise ValueError("AnalysisResult.score is required for rendering.")
    runtime = result.runtime
    lines: list[str] = []
    lines.append(f"# RunnerLedger report — {_cell(result.root)}")
    lines.append("")
    lines.append(f"**CI health: {score.score}/100 · Grade {score.grade} — {score.grade_label}**")
    lines.append("")
    lines.append(f"> {score.summary}")
    lines.append("")
    lines.append(f"Generated `{result.generated_at}` by RunnerLedger v{__version__}.")
    lines.append("")
    lines.append("## Snapshot")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | --- |")
    lines.append(f"| Workflows scanned | {result.workflow_count} |")
    lines.append(f"| Static rules evaluated | {result.rule_count} |")
    lines.append(f"| Findings | {result.finding_count} |")
    for severity in ("critical", "high", "medium", "low", "info"):
        count = sum(1 for finding in result.findings if finding.severity == severity)
        if count:
            lines.append(f"| {severity.capitalize()} findings | {count} |")
    if runtime is not None:
        lines.append(f"| Runs analyzed | {runtime.runs_analyzed} ({runtime.completed_runs} completed) |")
        lines.append(f"| Failed runs | {runtime.failed_runs} ({runtime.failure_rate:.1%}) |")
        lines.append(f"| Re-run attempts | {runtime.retry_runs} runs / {runtime.rerun_attempts} extra attempts |")
        lines.append(f"| Jobs analyzed | {runtime.jobs_analyzed} ({runtime.failed_jobs} failed) |")
        lines.append(f"| Billable minutes | {runtime.billable_minutes:,.1f} |")
        lines.append(f"| Estimated cost | ${runtime.billable_usd:,.2f} |")
        lines.append(f"| Failed-job minutes | {runtime.failed_billable_minutes:,.1f} (${runtime.failed_billable_usd:,.2f}) |")
        lines.append(f"| Median / p95 run duration | {_duration(runtime.median_duration_seconds)} / {_duration(runtime.p95_duration_seconds)} |")
    lines.append("")
    lines.append("## Score breakdown")
    lines.append("")
    lines.append("| Component | Score | Weight | Detail |")
    lines.append("| --- | ---: | ---: | --- |")
    weights = {"static": "60%" if score.runtime_score is not None else "100%", "runtime": "40%"}
    for component in score.components:
        lines.append(
            f"| {_cell(component.label)} | {component.value:.1f}/100 | {weights.get(component.key, '—')} | {_cell(component.detail)} |"
        )
    lines.append("")
    lines.append(
        "Scoring is a transparent heuristic: static deductions are capped at twice each rule's weight, "
        "and runtime health penalizes failure rate, re-runs and concentration. It is a prioritization aid, not a compliance audit."
    )
    lines.append("")

    lines.append(f"## Findings ({result.finding_count})")
    lines.append("")
    if not result.findings:
        lines.append("No findings — your workflows are in good shape. 🎉")
        lines.append("")
    else:
        for finding in result.findings:
            lines.extend(_finding_block(finding))

    if runtime is not None:
        lines.append("## Runtime")
        lines.append("")
        lines.append(
            f"Window: last **{runtime.window_days} days** · source `{runtime.repo}` · generated `{runtime.generated_at}`."
        )
        lines.append("")
        lines.append("### Billable minutes by runner OS")
        lines.append("")
        lines.append("| Runner OS | Minutes | Estimated cost |")
        lines.append("| --- | ---: | ---: |")
        for os_name in ("linux", "windows", "macos"):
            bucket = runtime.by_os.get(os_name, {"minutes": 0.0, "usd": 0.0})
            lines.append(f"| {os_name.capitalize()} | {bucket['minutes']:,.1f} | ${bucket['usd']:,.2f} |")
        lines.append("")
        lines.append("### Top workflows by billable minutes")
        lines.append("")
        if runtime.workflows:
            lines.append("| Workflow | Runs | Failed | Median | p95 | Minutes | Cost |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
            for wf in runtime.workflows[:10]:
                lines.append(
                    f"| {_cell(wf.workflow_name)} | {wf.runs} | {wf.failed_runs} | "
                    f"{_duration(wf.median_duration_seconds)} | {_duration(wf.p95_duration_seconds)} | "
                    f"{wf.billable_minutes:,.1f} | ${wf.billable_usd:,.2f} |"
                )
        else:
            lines.append("_No workflow runs found._")
        lines.append("")
        lines.append("### Top jobs by billable minutes")
        lines.append("")
        if runtime.jobs:
            lines.append("| Job | Workflow | Runs | Failed | Median | p95 | Minutes | Cost |")
            lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
            for job in runtime.jobs[:10]:
                lines.append(
                    f"| {_cell(job.name)} | {_cell(job.workflow_name)} | {job.jobs} | {job.failed_jobs} | "
                    f"{_duration(job.median_duration_seconds)} | {_duration(job.p95_duration_seconds)} | "
                    f"{job.billable_minutes:,.1f} | ${job.billable_usd:,.2f} |"
                )
        else:
            lines.append("_No completed jobs found._")
        lines.append("")
    else:
        lines.append("## Runtime")
        lines.append("")
        lines.append(
            "Runtime data was not collected. Run `runnerledger scan . --runtime owner/repo --format markdown` "
            "to add billable minutes, cost estimates and failure-rate signals."
        )
        lines.append("")

    lines.append("## Workflows")
    lines.append("")
    if result.workflows:
        lines.append("| Workflow | Path | Triggers | Jobs | Concurrency | Permissions |")
        lines.append("| --- | --- | --- | ---: | --- | --- |")
        for workflow in result.workflows:
            triggers = ", ".join(workflow.trigger_names) or "—"
            lines.append(
                f"| {_cell(workflow.name)} | {_code(workflow.path)} | {_cell(triggers)} | "
                f"{len(workflow.jobs)} | {'yes' if workflow.concurrency else 'no'} | "
                f"{'explicit' if workflow.permissions is not None else 'default'} |"
            )
    else:
        lines.append("_No workflow files found under `.github/workflows`._")
    lines.append("")

    if result.warnings or result.errors:
        lines.append("## Warnings and errors")
        lines.append("")
        for warning in result.warnings:
            lines.append(f"- ⚠️ {_cell(warning)}")
        for error in result.errors:
            lines.append(f"- ❌ {_cell(error)}")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        "*Costs are estimates using GitHub's standard hosted-runner per-minute rates "
        "(Linux $0.008, Windows $0.016, macOS $0.08) and per-job minute rounding. "
        "Override rates in `.runnerledger.toml`. RunnerLedger only performs read-only GET requests.*"
    )
    lines.append("")
    return "\n".join(lines)
