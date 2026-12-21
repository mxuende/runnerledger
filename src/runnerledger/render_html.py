"""Self-contained HTML dashboard renderer for RunnerLedger reports."""

from __future__ import annotations

import html
import math

from . import __version__
from .analyze import AnalysisResult
from .models import Finding
from .sanitize import clean_text

SEVERITIES = ("critical", "high", "medium", "low", "info")
SEVERITY_LABELS = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "info": "Info",
}


def _esc(value: object) -> str:
    return html.escape(clean_text(value), quote=True)


def _duration(seconds: float) -> str:
    if seconds <= 0:
        return "—"
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.1f}m"
    return f"{seconds / 3600:.1f}h"


def _money(value: float) -> str:
    return f"${value:,.2f}"


def _finding_card(finding: Finding) -> str:
    location = _esc(finding.workflow)
    if finding.job:
        location += f" <span class=\"sep\">›</span> job <code>{_esc(finding.job)}</code>"
    if finding.step is not None:
        location += f" <span class=\"sep\">›</span> step {finding.step}"
    parts = [
        f'<article class="finding sev-{_esc(finding.severity)}" data-severity="{_esc(finding.severity)}">',
        '  <div class="finding-head">',
        f'    <span class="badge badge-{_esc(finding.severity)}">{_esc(SEVERITY_LABELS.get(finding.severity, finding.severity))}</span>',
        f'    <span class="rule-id">{_esc(finding.rule_id)}</span>',
        f'    <h3>{_esc(finding.title)}</h3>',
        "  </div>",
        f'  <div class="finding-loc">{location}</div>',
        f'  <p class="finding-msg">{_esc(finding.message)}</p>',
        f'  <div class="fix"><span class="fix-label">Suggested fix</span><p>{_esc(finding.suggestion)}</p></div>',
    ]
    if finding.evidence:
        evidence = " ".join(str(finding.evidence).split())
        parts.append(f'  <pre class="evidence">{_esc(evidence)}</pre>')
    if finding.docs_url:
        parts.append(
            f'  <a class="docs-link" href="{_esc(finding.docs_url)}" target="_blank" rel="noopener">Rule documentation <span aria-hidden="true">→</span></a>'
        )
    parts.append("</article>")
    return "\n".join(parts)


def _runtime_section(result: AnalysisResult) -> str:
    runtime = result.runtime
    if runtime is None:
        return (
            '<section class="card muted-card">'
            '<div class="section-head"><div><h2>Runtime</h2>'
            "<p>No runtime data was collected for this report.</p></div></div>"
            '<p class="hint">Run <code>runnerledger scan . --runtime owner/repo --format html</code> '
            "to add billable minutes, cost estimates and failure-rate signals.</p>"
            "</section>"
        )

    kpis = [
        ("Runs analyzed", f"{runtime.runs_analyzed}", f"{runtime.completed_runs} completed · {runtime.cancelled_runs} cancelled"),
        ("Billable minutes", f"{runtime.billable_minutes:,.1f}", f"{runtime.jobs_analyzed} jobs · per-job rounding"),
        ("Estimated cost", _money(runtime.billable_usd), f"{_money(runtime.failed_billable_usd)} spent on failed jobs"),
        ("Failure rate", f"{runtime.failure_rate * 100:.1f}%", f"{runtime.failed_runs} failed runs"),
        ("Re-run attempts", f"{runtime.retry_runs}", f"{runtime.rerun_attempts} extra attempts"),
        ("Run duration", f"{_duration(runtime.median_duration_seconds)} / {_duration(runtime.p95_duration_seconds)}", "median / p95"),
    ]
    kpi_html = "\n".join(
        f'<div class="kpi"><span class="kpi-label">{_esc(label)}</span>'
        f'<strong class="kpi-value">{_esc(value)}</strong>'
        f'<span class="kpi-sub">{_esc(sub)}</span></div>'
        for label, value, sub in kpis
    )

    max_os = max((bucket["minutes"] for bucket in runtime.by_os.values()), default=0.0) or 1.0
    os_rows = []
    for os_name in ("linux", "windows", "macos"):
        bucket = runtime.by_os.get(os_name, {"minutes": 0.0, "usd": 0.0})
        width = max(0.0, min(100.0, bucket["minutes"] / max_os * 100.0))
        os_rows.append(
            f'<div class="bar-row"><span class="bar-label os-{os_name}">{_esc(os_name.capitalize())}</span>'
            f'<div class="bar-track"><div class="bar-fill os-{os_name}" style="width:{width:.1f}%"></div></div>'
            f'<span class="bar-value">{bucket["minutes"]:,.1f} min · {_money(bucket["usd"])}</span></div>'
        )

    workflow_rows = []
    for wf in runtime.workflows[:10]:
        workflow_rows.append(
            "<tr>"
            f'<td class="strong">{_esc(wf.workflow_name)}</td>'
            f'<td class="num">{wf.runs}</td>'
            f'<td class="num">{wf.failure_rate * 100:.0f}%</td>'
            f'<td class="num">{_duration(wf.median_duration_seconds)}</td>'
            f'<td class="num">{_duration(wf.p95_duration_seconds)}</td>'
            f'<td class="num">{wf.billable_minutes:,.1f}</td>'
            f'<td class="num">{_money(wf.billable_usd)}</td>'
            "</tr>"
        )
    job_rows = []
    for job in runtime.jobs[:10]:
        job_rows.append(
            "<tr>"
            f'<td class="strong">{_esc(job.name)}</td>'
            f'<td>{_esc(job.workflow_name)}</td>'
            f'<td class="num">{job.jobs}</td>'
            f'<td class="num">{job.failed_jobs}</td>'
            f'<td class="num">{_duration(job.median_duration_seconds)}</td>'
            f'<td class="num">{_duration(job.p95_duration_seconds)}</td>'
            f'<td class="num">{job.billable_minutes:,.1f}</td>'
            f'<td class="num">{_money(job.billable_usd)}</td>'
            "</tr>"
        )

    def table(headers: list[str], rows: list[str], empty: str) -> str:
        if not rows:
            return f'<p class="empty-inline">{_esc(empty)}</p>'
        head = "".join(f"<th>{_esc(h)}</th>" for h in headers)
        return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'

    return f"""
<section class="card">
  <div class="section-head">
    <div><h2>Runtime</h2><p>Last {runtime.window_days} days of workflow activity from <code>{_esc(runtime.repo)}</code>.</p></div>
    <span class="pill">estimated · standard rates</span>
  </div>
  <div class="kpi-grid">{kpi_html}</div>
  <div class="split">
    <div>
      <h3 class="subhead">Billable minutes by runner OS</h3>
      <div class="bars">{''.join(os_rows)}</div>
    </div>
    <div class="note-box">
      <h3 class="subhead">How estimates work</h3>
      <p>Each completed job is rounded up to whole minutes and priced using standard GitHub-hosted runner rates: Linux $0.008, Windows $0.016, macOS $0.08 per minute. Free-tier minutes, larger runners and discounts are not modeled — override rates in <code>.runnerledger.toml</code>.</p>
    </div>
  </div>
  <h3 class="subhead">Top workflows by billable minutes</h3>
  {table(["Workflow", "Runs", "Failed", "Median", "p95", "Minutes", "Cost"], workflow_rows, "No workflow runs were found in the selected window.")}
  <h3 class="subhead">Top jobs by billable minutes</h3>
  {table(["Job", "Workflow", "Runs", "Failed", "Median", "p95", "Minutes", "Cost"], job_rows, "No completed jobs were found.")}
</section>
"""


def _workflows_section(result: AnalysisResult) -> str:
    if not result.workflows:
        rows = '<p class="empty-inline">No workflow files were found under <code>.github/workflows</code>.</p>'
    else:
        body = []
        for workflow in result.workflows:
            triggers = "".join(f'<span class="trigger">{_esc(t)}</span>' for t in workflow.trigger_names) or "—"
            body.append(
                "<tr>"
                f'<td class="strong">{_esc(workflow.name)}</td>'
                f'<td><code>{_esc(workflow.path)}</code></td>'
                f'<td>{triggers}</td>'
                f'<td class="num">{len(workflow.jobs)}</td>'
                f'<td>{"yes" if workflow.concurrency else "—"}</td>'
                f'<td>{"explicit" if workflow.permissions is not None else "default"}</td>'
                "</tr>"
            )
        rows = (
            '<div class="table-wrap"><table><thead><tr>'
            "<th>Workflow</th><th>Path</th><th>Triggers</th><th>Jobs</th><th>Concurrency</th><th>Permissions</th>"
            f"</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
        )
    return f"""
<section class="card">
  <div class="section-head"><div><h2>Workflows</h2><p>Parsed statically with PyYAML — no workflow code is executed.</p></div></div>
  {rows}
</section>
"""


CSS = r"""
:root {
  --bg: #0a0f1e;
  --bg-soft: #0e1528;
  --panel: #111a2f;
  --panel-2: #16213a;
  --border: rgba(148, 163, 184, 0.16);
  --text: #e6edf7;
  --muted: #93a4bf;
  --faint: #6b7c96;
  --accent: #58a6ff;
  --accent-2: #7c8cff;
  --green: #3fb950;
  --yellow: #d6a02a;
  --orange: #f0883e;
  --red: #f85149;
  --purple: #bc8cff;
  --cyan: #39c5cf;
  --shadow: 0 18px 50px rgba(2, 6, 18, 0.45);
  --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
  --sans: "Inter", ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}
[data-theme="light"] {
  --bg: #f4f7fb;
  --bg-soft: #eef3f9;
  --panel: #ffffff;
  --panel-2: #f3f6fb;
  --border: rgba(15, 23, 42, 0.1);
  --text: #101828;
  --muted: #475467;
  --faint: #667085;
  --accent: #1f6feb;
  --accent-2: #5b5bd6;
  --green: #1a7f37;
  --yellow: #9a6700;
  --orange: #bc4c00;
  --red: #cf222e;
  --purple: #8250df;
  --cyan: #0e7c86;
  --shadow: 0 14px 40px rgba(15, 23, 42, 0.08);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background:
    radial-gradient(1100px 500px at 15% -10%, rgba(88, 166, 255, 0.16), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(188, 140, 255, 0.12), transparent 55%),
    var(--bg);
  color: var(--text);
  font-family: var(--sans);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
.wrap { width: min(1180px, calc(100% - 40px)); margin: 0 auto; }
.topbar { border-bottom: 1px solid var(--border); background: color-mix(in srgb, var(--bg) 82%, transparent); backdrop-filter: blur(10px); position: sticky; top: 0; z-index: 10; }
.topbar-inner { display: flex; align-items: center; justify-content: space-between; height: 60px; }
.brand { display: inline-flex; align-items: center; gap: 10px; color: var(--text); text-decoration: none; font-weight: 700; letter-spacing: -0.01em; }
.brand svg { width: 26px; height: 26px; }
.brand small { color: var(--muted); font-weight: 500; font-size: 12px; margin-left: 2px; }
.actions { display: flex; gap: 8px; }
button { font: inherit; color: var(--text); background: var(--panel); border: 1px solid var(--border); border-radius: 9px; padding: 7px 12px; cursor: pointer; transition: border-color .15s, transform .15s, background .15s; }
button:hover { border-color: var(--accent); transform: translateY(-1px); }
button:focus-visible, input:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
main { padding: 34px 0 40px; display: grid; gap: 22px; }
.card { background: linear-gradient(180deg, color-mix(in srgb, var(--panel) 94%, white 6%), var(--panel)); border: 1px solid var(--border); border-radius: 18px; padding: 26px 28px; box-shadow: var(--shadow); }
.hero { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 32px; align-items: center; padding: 34px 36px; position: relative; overflow: hidden; }
.hero::after { content: ""; position: absolute; inset: auto -80px -140px auto; width: 360px; height: 360px; background: radial-gradient(circle, rgba(88,166,255,.18), transparent 65%); pointer-events: none; }
.eyebrow { font-size: 11px; letter-spacing: .16em; font-weight: 700; color: var(--accent); margin-bottom: 8px; }
h1 { font-size: clamp(24px, 3.2vw, 36px); line-height: 1.15; letter-spacing: -0.025em; margin: 0 0 12px; overflow-wrap: anywhere; }
h2 { font-size: 20px; letter-spacing: -0.015em; margin: 0; }
h3 { margin: 0; }
.lede { color: var(--muted); font-size: 16px; max-width: 720px; margin: 0 0 18px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; padding: 5px 11px; border-radius: 999px; background: var(--panel-2); border: 1px solid var(--border); color: var(--muted); }
.chip b { color: var(--text); font-weight: 650; }
.score-ring { position: relative; width: 168px; height: 168px; flex: none; }
.score-ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
.ring-bg { fill: none; stroke: var(--panel-2); stroke-width: 11; }
.ring-fg { fill: none; stroke-width: 11; stroke-linecap: round; transition: stroke-dashoffset .8s ease; }
.grade-A { stroke: var(--green); color: var(--green); }
.grade-B { stroke: var(--cyan); color: var(--cyan); }
.grade-C { stroke: var(--yellow); color: var(--yellow); }
.grade-D { stroke: var(--orange); color: var(--orange); }
.grade-F { stroke: var(--red); color: var(--red); }
.ring-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 0; }
.ring-center strong { font-size: 46px; line-height: 1; letter-spacing: -0.04em; }
.ring-center small { color: var(--muted); font-size: 12px; margin-top: 4px; }
.ring-center .grade { font-size: 12px; font-weight: 700; margin-top: 4px; }
.section-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.section-head p { color: var(--muted); margin: 4px 0 0; font-size: 13.5px; }
.pill { display: inline-flex; align-items: center; white-space: nowrap; font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px; background: color-mix(in srgb, var(--accent) 14%, transparent); color: var(--accent); border: 1px solid color-mix(in srgb, var(--accent) 35%, transparent); }
.kpi-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 22px; }
.kpi { background: var(--panel-2); border: 1px solid var(--border); border-radius: 13px; padding: 15px 16px; display: flex; flex-direction: column; gap: 2px; }
.kpi-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; font-weight: 600; }
.kpi-value { font-size: 24px; letter-spacing: -0.02em; font-weight: 700; }
.kpi-sub { font-size: 12px; color: var(--faint); }
.split { display: grid; grid-template-columns: 1.15fr .85fr; gap: 22px; align-items: start; margin-bottom: 22px; }
.subhead { font-size: 13px; text-transform: uppercase; letter-spacing: .07em; color: var(--muted); margin: 22px 0 10px; }
.split .subhead { margin-top: 0; }
.bars { display: grid; gap: 10px; }
.bar-row { display: grid; grid-template-columns: 74px minmax(0, 1fr) 170px; gap: 12px; align-items: center; font-size: 13px; }
.bar-label { font-weight: 600; }
.bar-track { height: 10px; border-radius: 999px; background: var(--panel-2); overflow: hidden; border: 1px solid var(--border); }
.bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); min-width: 2px; }
.bar-fill.os-windows { background: linear-gradient(90deg, #39c5cf, #58a6ff); }
.bar-fill.os-macos { background: linear-gradient(90deg, #bc8cff, #f0883e); }
.bar-value { text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.note-box { background: var(--panel-2); border: 1px solid var(--border); border-radius: 13px; padding: 16px 18px; font-size: 13px; color: var(--muted); }
.note-box p { margin: 0; }
.table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 12px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .07em; color: var(--faint); font-weight: 700; padding: 10px 13px; background: var(--panel-2); border-bottom: 1px solid var(--border); white-space: nowrap; }
td { padding: 10px 13px; border-bottom: 1px solid var(--border); vertical-align: top; }
tbody tr:last-child td { border-bottom: 0; }
tbody tr:hover td { background: color-mix(in srgb, var(--accent) 6%, transparent); }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.strong { font-weight: 600; }
code { font-family: var(--mono); font-size: .9em; background: var(--panel-2); border: 1px solid var(--border); border-radius: 6px; padding: 1px 5px; }
.trigger { display: inline-block; font-family: var(--mono); font-size: 11.5px; padding: 2px 7px; border-radius: 6px; background: var(--panel-2); border: 1px solid var(--border); margin: 1px 3px 1px 0; }
.muted-card { opacity: .92; }
.hint { color: var(--muted); font-size: 13.5px; margin: 0; }
.empty-inline { color: var(--muted); font-size: 13.5px; margin: 8px 0; }
.components { display: grid; gap: 14px; }
.component { display: grid; grid-template-columns: 190px minmax(0, 1fr) 84px; gap: 16px; align-items: center; }
.component-name { font-weight: 600; font-size: 14px; }
.component-detail { color: var(--muted); font-size: 12.5px; }
.component-score { text-align: right; font-variant-numeric: tabular-nums; font-weight: 700; }
.meter { height: 9px; background: var(--panel-2); border-radius: 999px; overflow: hidden; margin-top: 5px; border: 1px solid var(--border); }
.meter-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); }
.meter-fill.good { background: linear-gradient(90deg, var(--green), #56d364); }
.meter-fill.warn { background: linear-gradient(90deg, var(--yellow), var(--orange)); }
.meter-fill.bad { background: linear-gradient(90deg, var(--orange), var(--red)); }
.finding-tools { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; margin-bottom: 16px; }
.filters { display: flex; flex-wrap: wrap; gap: 6px; }
.filter { padding: 5px 11px; font-size: 12.5px; border-radius: 999px; background: transparent; }
.filter.active { background: color-mix(in srgb, var(--accent) 18%, transparent); border-color: var(--accent); color: var(--accent); }
.search { background: var(--panel-2); border: 1px solid var(--border); border-radius: 9px; color: var(--text); padding: 7px 12px; font: inherit; font-size: 13px; min-width: 220px; }
.finding-list { display: grid; gap: 12px; }
.finding { border: 1px solid var(--border); border-left: 3px solid var(--muted); border-radius: 12px; padding: 16px 18px; background: var(--panel-2); }
.finding.sev-critical { border-left-color: var(--red); }
.finding.sev-high { border-left-color: var(--orange); }
.finding.sev-medium { border-left-color: var(--yellow); }
.finding.sev-low { border-left-color: var(--accent); }
.finding.sev-info { border-left-color: var(--faint); }
.finding-head { display: flex; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 5px; }
.finding-head h3 { font-size: 15.5px; letter-spacing: -0.01em; }
.badge { font-size: 10.5px; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; padding: 2px 8px; border-radius: 999px; border: 1px solid currentColor; }
.badge-critical { color: var(--red); background: color-mix(in srgb, var(--red) 12%, transparent); }
.badge-high { color: var(--orange); background: color-mix(in srgb, var(--orange) 12%, transparent); }
.badge-medium { color: var(--yellow); background: color-mix(in srgb, var(--yellow) 12%, transparent); }
.badge-low { color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, transparent); }
.badge-info { color: var(--muted); background: color-mix(in srgb, var(--muted) 12%, transparent); }
.rule-id { font-family: var(--mono); font-size: 12px; color: var(--muted); }
.finding-loc { font-family: var(--mono); font-size: 12px; color: var(--faint); margin-bottom: 8px; word-break: break-word; }
.finding-loc .sep { margin: 0 2px; }
.finding-msg { margin: 0 0 10px; font-size: 13.5px; color: var(--text); }
.fix { background: color-mix(in srgb, var(--green) 8%, var(--panel)); border: 1px solid color-mix(in srgb, var(--green) 22%, transparent); border-radius: 9px; padding: 9px 12px; font-size: 13px; }
.fix-label { display: block; font-size: 10.5px; font-weight: 800; letter-spacing: .09em; text-transform: uppercase; color: var(--green); margin-bottom: 2px; }
.fix p { margin: 0; }
.evidence { margin: 10px 0 0; padding: 9px 12px; background: var(--bg-soft); border: 1px solid var(--border); border-radius: 9px; font-family: var(--mono); font-size: 12px; color: var(--muted); white-space: pre-wrap; word-break: break-word; overflow-x: auto; }
.docs-link { display: inline-block; margin-top: 10px; font-size: 12.5px; color: var(--accent); text-decoration: none; font-weight: 600; }
.docs-link:hover { text-decoration: underline; }
.empty-state { color: var(--muted); text-align: center; padding: 24px; border: 1px dashed var(--border); border-radius: 12px; }
.warn-list { margin: 0; padding-left: 20px; color: var(--muted); font-size: 13.5px; display: grid; gap: 6px; }
.warn-list .err { color: var(--red); }
.warn-list .warn { color: var(--yellow); }
footer { border-top: 1px solid var(--border); margin-top: 10px; padding: 22px 0 34px; color: var(--faint); font-size: 12.5px; }
footer .wrap { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
a { color: var(--accent); }
[hidden] { display: none !important; }
@media (max-width: 820px) {
  .hero { grid-template-columns: 1fr; padding: 26px 22px; }
  .score-ring { width: 140px; height: 140px; }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .split { grid-template-columns: 1fr; }
  .component { grid-template-columns: 1fr; gap: 6px; }
  .component-score { text-align: left; }
  .card { padding: 20px 18px; border-radius: 15px; }
  .bar-row { grid-template-columns: 64px minmax(0, 1fr); }
  .bar-value { grid-column: 1 / -1; text-align: left; }
  .wrap { width: min(100% - 24px, 1180px); }
}
@media print {
  :root { --bg: #fff; --panel: #fff; --panel-2: #f6f8fa; --text: #111; --muted: #444; --faint: #666; --border: #d0d7de; --shadow: none; }
  body { background: #fff; }
  .topbar, .finding-tools { display: none; }
  .card { break-inside: avoid; box-shadow: none; border: 1px solid #d0d7de; }
  .finding { break-inside: avoid; }
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""

JS = r"""
(function () {
  var root = document.documentElement;
  var toggle = document.getElementById('themeToggle');
  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    if (toggle) toggle.textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
  }
  try {
    var saved = window.localStorage.getItem('runnerledger-theme');
    if (saved === 'light' || saved === 'dark') applyTheme(saved);
  } catch (e) {}
  if (toggle) {
    toggle.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try { window.localStorage.setItem('runnerledger-theme', next); } catch (e) {}
    });
  }
  var cards = Array.prototype.slice.call(document.querySelectorAll('.finding'));
  var buttons = Array.prototype.slice.call(document.querySelectorAll('.filter'));
  var search = document.getElementById('findingSearch');
  var empty = document.getElementById('emptyState');
  var count = document.getElementById('visibleCount');
  var active = 'all';
  function applyFilters() {
    var q = (search && search.value || '').trim().toLowerCase();
    var visible = 0;
    cards.forEach(function (card) {
      var matchSeverity = active === 'all' || card.getAttribute('data-severity') === active;
      var matchText = !q || card.textContent.toLowerCase().indexOf(q) !== -1;
      var show = matchSeverity && matchText;
      card.hidden = !show;
      if (show) visible += 1;
    });
    if (count) count.textContent = visible + ' of ' + cards.length + ' shown';
    if (empty) empty.hidden = visible !== 0 || cards.length === 0;
  }
  buttons.forEach(function (button) {
    button.addEventListener('click', function () {
      active = button.getAttribute('data-filter') || 'all';
      buttons.forEach(function (b) { b.classList.toggle('active', b === button); });
      applyFilters();
    });
  });
  if (search) search.addEventListener('input', applyFilters);
})();
"""


def render_html(result: AnalysisResult) -> str:
    """Render a complete, self-contained HTML report (no external assets)."""

    score = result.score
    if score is None:
        raise ValueError("AnalysisResult.score is required for rendering.")
    runtime = result.runtime

    counts = {sev: 0 for sev in SEVERITIES}
    for finding in result.findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    count_chips = "".join(
        f'<span class="chip"><b>{counts[sev]}</b> {sev}</span>' for sev in SEVERITIES if counts.get(sev)
    ) or '<span class="chip">no findings</span>'

    chips = [
        f'<span class="chip"><b>{result.workflow_count}</b> workflows</span>',
        f'<span class="chip"><b>{result.rule_count}</b> rules evaluated</span>',
        f'<span class="chip"><b>{result.finding_count}</b> findings</span>',
    ]
    if runtime is not None:
        chips.append(f'<span class="chip"><b>{runtime.billable_minutes:,.0f}</b> billable minutes</span>')
        chips.append(f'<span class="chip"><b>{_money(runtime.billable_usd)}</b> estimated cost</span>')

    radius = 56.0
    circumference = 2 * math.pi * radius
    dash_offset = circumference * (1 - max(0, min(100, score.score)) / 100.0)
    grade_class = f"grade-{score.grade}" if score.grade in "ABCDF" else ""

    component_rows = []
    for component in score.components:
        tone = "good" if component.value >= 85 else "warn" if component.value >= 65 else "bad"
        width = max(0.0, min(100.0, component.value))
        component_rows.append(
            f'<div class="component"><div><div class="component-name">{_esc(component.label)}</div>'
            f'<div class="component-detail">{_esc(component.detail)}</div></div>'
            f'<div class="meter"><div class="meter-fill {tone}" style="width:{width:.1f}%"></div></div>'
            f'<div class="component-score">{component.value:.1f} / 100</div></div>'
        )

    if result.findings:
        filter_buttons = ['<button class="filter active" type="button" data-filter="all">All</button>']
        for sev in SEVERITIES:
            if counts.get(sev):
                filter_buttons.append(
                    f'<button class="filter" type="button" data-filter="{sev}">{SEVERITY_LABELS[sev]} ({counts[sev]})</button>'
                )
        tools = (
            '<div class="finding-tools"><div class="filters">'
            + "".join(filter_buttons)
            + '</div><div class="search-wrap"><input id="findingSearch" class="search" type="search" '
            'placeholder="Search rule, file, job…" aria-label="Search findings"></div></div>'
        )
        findings_html = (
            tools
            + '<div class="finding-list" id="findingList">'
            + "\n".join(_finding_card(f) for f in result.findings)
            + "</div>"
            + f'<p class="empty-state" id="emptyState" hidden>No findings match the current filter.</p>'
            + f'<p class="hint" id="visibleCount" style="margin-top:12px">{len(result.findings)} of {len(result.findings)} shown</p>'
        )
    else:
        findings_html = (
            '<p class="empty-state">No findings — your workflows are in good shape. 🎉</p>'
        )

    diagnostics = ""
    if result.warnings or result.errors:
        items = "".join(f'<li class="warn">⚠️ {_esc(w)}</li>' for w in result.warnings) + "".join(
            f'<li class="err">❌ {_esc(e)}</li>' for e in result.errors
        )
        diagnostics = (
            '<section class="card"><div class="section-head"><div><h2>Warnings and errors</h2>'
            "<p>Partial data is shown as-is; fix these for a complete report.</p></div></div>"
            f'<ul class="warn-list">{items}</ul></section>'
        )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="RunnerLedger v{__version__}">
<title>RunnerLedger report — {_esc(result.root)}</title>
<style>{CSS}</style>
</head>
<body>
<header class="topbar">
  <div class="wrap topbar-inner">
    <a class="brand" href="https://github.com/mxuende/runnerledger" target="_blank" rel="noopener">
      <svg viewBox="0 0 32 32" fill="none" aria-hidden="true"><rect x="3" y="3" width="26" height="26" rx="8" fill="#1f6feb"/><path d="M9 11h10M9 16h7M9 21h5" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><path d="M19.5 20.5l2.4 2.4 4.1-4.6" stroke="#7ee787" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
      RunnerLedger <small>v{__version__}</small>
    </a>
    <div class="actions">
      <button id="themeToggle" type="button">Light mode</button>
      <button type="button" onclick="window.print()">Print / PDF</button>
    </div>
  </div>
</header>
<main class="wrap">
  <section class="hero card">
    <div class="hero-main">
      <div class="eyebrow">CI HEALTH REPORT</div>
      <h1>{_esc(result.root)}</h1>
      <p class="lede">{_esc(score.summary)}</p>
      <div class="chips">{''.join(chips)}{count_chips}</div>
    </div>
    <div class="score-ring" role="img" aria-label="Health score {score.score} out of 100, grade {score.grade}">
      <svg viewBox="0 0 140 140" aria-hidden="true">
        <circle class="ring-bg" cx="70" cy="70" r="{radius:.0f}"></circle>
        <circle class="ring-fg {grade_class}" cx="70" cy="70" r="{radius:.0f}" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"></circle>
      </svg>
      <div class="ring-center"><strong>{score.score}</strong><small>/ 100</small><span class="grade {grade_class}">Grade {_esc(score.grade)} · {_esc(score.grade_label)}</span></div>
    </div>
  </section>

  <section class="card">
    <div class="section-head">
      <div><h2>Score breakdown</h2><p>Transparent, reproducible heuristics — no black-box AI scoring.</p></div>
      <span class="pill">{'60% static + 40% runtime' if runtime is not None and runtime.runs_analyzed else 'static only'}</span>
    </div>
    <div class="components">{''.join(component_rows)}</div>
  </section>

  {_runtime_section(result)}

  <section class="card" id="findings">
    <div class="section-head">
      <div><h2>Findings</h2><p>Prioritized by severity, then by estimated cost impact. Every item includes a concrete fix.</p></div>
      <span class="pill">{result.finding_count} total</span>
    </div>
    {findings_html}
  </section>

  {_workflows_section(result)}
  {diagnostics}
</main>
<footer>
  <div class="wrap">
    <span>Generated {_esc(result.generated_at)} · RunnerLedger v{__version__} · read-only analysis</span>
    <span>Costs are estimates using standard GitHub-hosted runner rates; configure <code>[rates]</code> in <code>.runnerledger.toml</code>.</span>
  </div>
</footer>
<script>{JS}</script>
</body>
</html>
"""
