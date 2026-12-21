"""Terminal renderer for RunnerLedger analysis results."""

from __future__ import annotations

from . import __version__
from .analyze import AnalysisResult
from .models import Finding
from .sanitize import clean_text

RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
SEVERITY_COLORS = {
    "critical": "\x1b[91m",
    "high": "\x1b[91m",
    "medium": "\x1b[33m",
    "low": "\x1b[36m",
    "info": "\x1b[2m",
}
GRADE_COLORS = {
    "A": "\x1b[92m",
    "B": "\x1b[96m",
    "C": "\x1b[33m",
    "D": "\x1b[33m",
    "F": "\x1b[91m",
}


def _style(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{RESET}" if enabled else text


def _fmt_int(value: float) -> str:
    return f"{value:,.0f}"


def _fmt_duration(seconds: float) -> str:
    if seconds <= 0:
        return "-"
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


def _bar(value: float, width: int = 20) -> str:
    filled = max(0, min(width, round(value / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def _truncate(text: str, width: int) -> str:
    clean = clean_text(text)
    return clean if len(clean) <= width else clean[: width - 1] + "…"


def render_terminal(
    result: AnalysisResult,
    *,
    color: bool = False,
    max_findings: int | None = 10,
) -> str:
    """Render an analysis result as readable terminal text."""

    score = result.score
    if score is None:
        raise ValueError("AnalysisResult.score is required for rendering.")
    lines: list[str] = []
    rule = "─" * 64
    lines.append(_style("RunnerLedger", BOLD, color) + _style(f" v{__version__}  ·  CI health report", DIM, color))
    lines.append(f"Repository  {clean_text(result.root)}")
    lines.append(f"Generated   {result.generated_at}")
    lines.append(rule)

    grade_color = GRADE_COLORS.get(score.grade, "")
    lines.append(
        f"  HEALTH SCORE   {_style(f'{score.score:>3} / 100', BOLD + grade_color, color)}"
        f"   Grade {_style(score.grade, BOLD + grade_color, color)} · {score.grade_label}"
    )
    lines.append(f"  {_style(_bar(score.score), grade_color, color)}")
    lines.append(f"  {score.summary}")
    for component in score.components:
        lines.append(
            f"  {component.label:<18} {component.value:>5.1f}/100  "
            + _style(component.detail, DIM, color)
        )

    counts: dict[str, int] = {}
    for finding in result.findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    lines.append("")
    metrics = (
        f"  Workflows {result.workflow_count}   Findings {result.finding_count}   Rules {result.rule_count}"
    )
    if result.runtime is not None:
        runtime = result.runtime
        metrics += (
            f"   Runtime {runtime.runs_analyzed} runs · {_fmt_int(runtime.billable_minutes)} min"
            f" · ${runtime.billable_usd:,.2f}"
        )
    lines.append(metrics)
    if counts:
        parts = [
            _style(f"{counts.get(sev, 0)} {sev}", SEVERITY_COLORS.get(sev, ""), color)
            for sev in ("critical", "high", "medium", "low", "info")
            if counts.get(sev, 0)
        ]
        lines.append("  Severity  " + " · ".join(parts))
    lines.append(rule)

    runtime = result.runtime
    if runtime is not None:
        lines.append(_style("RUNTIME · top workflows by billable minutes", BOLD, color))
        if runtime.workflows:
            header = f"  {'Workflow':<32} {'Runs':>5} {'Fail':>6} {'Median':>8} {'P95':>8} {'Minutes':>9} {'Cost':>9}"
            lines.append(_style(header, DIM, color))
            for wf in runtime.workflows[:5]:
                name = _truncate(wf.workflow_name, 32)
                lines.append(
                    f"  {name:<32} {wf.runs:>5} {wf.failure_rate * 100:>5.0f}% "
                    f"{_fmt_duration(wf.median_duration_seconds):>8} {_fmt_duration(wf.p95_duration_seconds):>8} "
                    f"{_fmt_int(wf.billable_minutes):>9} {'$' + format(wf.billable_usd, ',.2f'):>9}"
                )
            lines.append(
                f"  {runtime.completed_runs} completed · {runtime.failed_runs} failed · "
                f"{runtime.retry_runs} re-runs · {_fmt_int(runtime.failed_billable_minutes)} failed minutes "
                f"(${runtime.failed_billable_usd:,.2f})"
            )
        else:
            lines.append("  No workflow runs were found in the selected window.")
        lines.append(rule)

    lines.append(_style(f"FINDINGS · {result.finding_count} total", BOLD, color))
    if not result.findings:
        lines.append("  No findings. Nice work — keep the workflows boring.")
    else:
        shown = result.findings if max_findings is None else result.findings[:max_findings]
        for finding in shown:
            lines.extend(_render_finding(finding, color))
        remaining = result.finding_count - len(shown)
        if remaining > 0:
            lines.append(
                f"  … and {remaining} more finding{'s' if remaining != 1 else ''}. "
                "Use --format markdown or --html for the full report."
            )
    if runtime is None:
        lines.append("")
        lines.append(
            _style(
                "Runtime not analyzed. Add --runtime owner/repo for billable minutes, cost and failure signals.",
                DIM,
                color,
            )
        )
    for warning in result.warnings[:4]:
        lines.append(_style(f"WARN  {clean_text(warning)}", "\x1b[33m", color))
    for error in result.errors:
        lines.append(_style(f"ERROR {clean_text(error)}", "\x1b[91m", color))
    lines.append(rule)
    lines.append(
        _style(
            "Estimates use standard GitHub-hosted runner rates (configurable in .runnerledger.toml).",
            DIM,
            color,
        )
    )
    return "\n".join(lines)


def _render_finding(finding: Finding, color: bool) -> list[str]:
    sev = finding.severity.upper()
    sev_color = SEVERITY_COLORS.get(finding.severity, "")
    lines = [
        f"  [{_style(sev, BOLD + sev_color, color)}] {_style(finding.rule_id, BOLD, color)} · {finding.title}"
    ]
    location = finding.workflow
    if finding.job:
        location += f" · job {finding.job}"
    if finding.step is not None:
        location += f" · step {finding.step}"
    lines.append(f"    {_style(clean_text(location), DIM, color)}")
    lines.append(f"    {clean_text(finding.message)}")
    lines.append(f"    {_style('Fix:', BOLD, color)} {clean_text(finding.suggestion)}")
    if finding.evidence:
        evidence = clean_text(finding.evidence)
        lines.append(f"    {_style('Evidence:', DIM, color)} {_truncate(evidence, 140)}")
    if finding.docs_url:
        lines.append(f"    {_style('Docs:', DIM, color)} {finding.docs_url}")
    lines.append("")
    return lines
