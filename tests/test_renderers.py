from __future__ import annotations

import html
import re
import tempfile
import unittest
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path

from runnerledger.analyze import AnalysisResult, analyze
from runnerledger.config import Config
from runnerledger.models import Finding, Workflow, finding_sort_key
from runnerledger.render_html import render_html
from runnerledger.render_markdown import render_markdown
from runnerledger.render_terminal import render_terminal
from runnerledger.runtime import build_runtime_summary, runtime_findings
from runnerledger.sanitize import clean_text
from runnerledger.scoring import compute_score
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


@contextmanager
def _temp_dir(prefix: str = "renderers-"):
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


def _populated_result(root: Path) -> AnalysisResult:
    write_workflow(root, MESSY_WORKFLOW, name="ci.yml")
    result = analyze(root)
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
    runtime = build_runtime_summary("octo/messy", runs, jobs, days=14)
    result.runtime = runtime
    result.findings = sorted(
        result.findings + runtime_findings(runtime), key=finding_sort_key
    )
    result.score = compute_score(result.findings, runtime)
    result.warnings = ["Synthetic warning"]
    result.errors = ["Synthetic error"]
    return result


def _empty_result(
    *,
    runtime=None,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
) -> AnalysisResult:
    return AnalysisResult(
        root="empty-repo",
        generated_at="2026-01-02T03:04:05Z",
        config=Config(),
        workflows=[],
        findings=[],
        runtime=runtime,
        score=compute_score([], runtime),
        warnings=list(warnings or []),
        errors=list(errors or []),
    )


class _MarkupValidator(HTMLParser):
    VOID = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.ids: list[str] = []
        self.tags: list[str] = []
        self.errors: list[str] = []

    def _record_attrs(self, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key == "id" and value is not None:
                self.ids.append(value)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        self._record_attrs(attrs)
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.tags.append(tag)
        self._record_attrs(attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}>; stack tail={self.stack[-3:]}")
            return
        self.stack.pop()


def _assert_html_valid(test: unittest.TestCase, markup: str) -> _MarkupValidator:
    parser = _MarkupValidator()
    parser.feed(markup)
    parser.close()
    test.assertEqual(parser.errors, [])
    test.assertEqual(parser.stack, [])
    test.assertEqual(len(parser.ids), len(set(parser.ids)), "duplicate HTML ids")
    test.assertIn("html", parser.tags)
    test.assertIn("head", parser.tags)
    test.assertIn("body", parser.tags)
    return parser


def _assert_markdown_tables_valid(test: unittest.TestCase, text: str) -> None:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("|"):
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    test.assertTrue(blocks, "expected at least one Markdown table")
    for block in blocks:
        test.assertGreaterEqual(len(block), 2, block)
        widths = {len(re.findall(r"(?<!\\)\|", row)) - 1 for row in block}
        test.assertEqual(len(widths), 1, f"ragged Markdown table: {block}")
        test.assertRegex(
            block[1],
            r"^\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|$",
            f"bad Markdown table separator: {block[1]}",
        )


class RendererTests(unittest.TestCase):
    def test_terminal_clean_repo(self):
        with _temp_dir() as root:
            write_workflow(root, CLEAN_WORKFLOW)
            result = analyze(root)
            self.assertEqual(result.findings, [])

            text = render_terminal(result)

            self.assertIn("RunnerLedger v", text)
            self.assertIn("CI health report", text)
            self.assertIn(f"Repository  {result.root}", text)
            self.assertRegex(text, r"HEALTH SCORE\s+100 / 100\s+Grade A · Healthy")
            self.assertIn("Workflows 1   Findings 0   Rules 12", text)
            self.assertIn("FINDINGS · 0 total", text)
            self.assertIn("No findings. Nice work — keep the workflows boring.", text)
            self.assertIn("Runtime not analyzed. Add --runtime owner/repo", text)
            self.assertNotIn("Severity  ", text)
            self.assertNotIn("\x1b[", text)
            self.assertEqual(text, render_terminal(result))

    def test_terminal_populated_repo_with_findings_and_runtime(self):
        with _temp_dir() as root:
            result = _populated_result(root)
            self.assertEqual(result.finding_count, 11)
            self.assertEqual(result.score.score, 71)

            text = render_terminal(result, max_findings=None)

            expected = [
                "RUNTIME · top workflows by billable minutes",
                "Workflow                          Runs   Fail   Median",
                "Messy CI                            10    40%    20.0m    20.0m       200     $1.60",
                "10 completed · 4 failed · 4 re-runs · 80 failed minutes ($0.64)",
                "Workflows 1   Findings 11   Rules 12   Runtime 10 runs · 200 min · $1.60",
                "Severity  1 high · 7 medium · 3 low",
                "FINDINGS · 11 total",
                "[HIGH] RT201 · Workflow failure rate is high",
                "[MEDIUM] RL101 · No concurrency group cancels superseded runs",
                "[LOW] RT204 · One job dominates billable minutes",
                "Fix:",
                "Evidence:",
                "Docs:",
                "WARN  Synthetic warning",
                "ERROR Synthetic error",
            ]
            for item in expected:
                self.assertIn(item, text)
            for finding in result.findings:
                self.assertIn(finding.rule_id, text)
            self.assertNotIn("Runtime not analyzed.", text)
            self.assertNotIn("… and ", text)
            self.assertNotIn("\x1b[", text)
            self.assertEqual(text, render_terminal(result, max_findings=None))

    def test_terminal_color_opt_in_and_truncation(self):
        with _temp_dir() as root:
            result = _populated_result(root)

            plain = render_terminal(result)
            colored = render_terminal(result, color=True)
            self.assertNotIn("\x1b[", plain)
            self.assertIn("\x1b[", colored)
            self.assertIn("\x1b[0m", colored)
            self.assertEqual(re.sub(r"\x1b\[[0-9;]*m", "", colored), plain)

            one = render_terminal(result, max_findings=1)
            self.assertIn(f"… and {result.finding_count - 1} more findings.", one)
            self.assertIn(result.findings[0].title, one)
            self.assertNotIn(result.findings[1].title, one)

            almost = render_terminal(result, max_findings=result.finding_count - 1)
            self.assertIn(
                "… and 1 more finding. Use --format markdown or --html for the full report.",
                almost,
            )

    def test_markdown_clean_repo(self):
        with _temp_dir() as root:
            write_workflow(root, CLEAN_WORKFLOW)
            result = analyze(root)

            text = render_markdown(result)

            expected = [
                f"# RunnerLedger report — {result.root}",
                "**CI health: 100/100 · Grade A — Healthy**",
                f"Generated `{result.generated_at}` by RunnerLedger v",
                "## Snapshot",
                "| Workflows scanned | 1 |",
                "| Static rules evaluated | 12 |",
                "| Findings | 0 |",
                "## Score breakdown",
                "| Workflow hygiene | 100.0/100 | 100% |",
                "## Findings (0)",
                "No findings — your workflows are in good shape. 🎉",
                "## Runtime",
                "Runtime data was not collected. Run `runnerledger scan . --runtime owner/repo --format markdown`",
                "## Workflows",
                "| CI | `.github/workflows/ci.yml` | push | 1 | yes | explicit |",
            ]
            for item in expected:
                self.assertIn(item, text)
            self.assertNotIn("## Warnings and errors", text)
            self.assertNotIn("\x1b[", text)
            _assert_markdown_tables_valid(self, text)
            self.assertEqual(text, render_markdown(result))

    def test_markdown_populated_repo(self):
        with _temp_dir() as root:
            result = _populated_result(root)

            text = render_markdown(result)

            expected = [
                f"# RunnerLedger report — {result.root}",
                "**CI health: 71/100 · Grade C — Needs attention**",
                "| Findings | 11 |",
                "| High findings | 1 |",
                "| Medium findings | 7 |",
                "| Low findings | 3 |",
                "| Runs analyzed | 10 (10 completed) |",
                "| Failed runs | 4 (40.0%) |",
                "| Re-run attempts | 4 runs / 4 extra attempts |",
                "| Jobs analyzed | 10 (4 failed) |",
                "| Billable minutes | 200.0 |",
                "| Estimated cost | $1.60 |",
                "| Failed-job minutes | 80.0 ($0.64) |",
                "| Median / p95 run duration | 20.0m / 20.0m |",
                "| Workflow hygiene | 82.0/100 | 60% |",
                "| Runtime health | 55.0/100 | 40% |",
                "## Findings (11)",
                "### 🟠 HIGH · RT201 — Workflow failure rate is high",
                "### 🟡 MEDIUM · RL101 — No concurrency group cancels superseded runs",
                "### 🔵 LOW · RT204 — One job dominates billable minutes",
                "Window: last **14 days** · source `octo/messy`",
                "| Linux | 200.0 | $1.60 |",
                "| Windows | 0.0 | $0.00 |",
                "| Macos | 0.0 | $0.00 |",
                "| Messy CI | 10 | 4 | 20.0m | 20.0m | 200.0 | $1.60 |",
                "| build | Messy CI | 10 | 4 | 20.0m | 20.0m | 200.0 | $1.60 |",
                "| Messy | `.github/workflows/ci.yml` | pull_request, push | 1 | no | default |",
                "## Warnings and errors",
                "- ⚠️ Synthetic warning",
                "- ❌ Synthetic error",
            ]
            for item in expected:
                self.assertIn(item, text)
            for finding in result.findings:
                self.assertIn(finding.rule_id, text)
            self.assertNotIn("\x1b[", text)
            _assert_markdown_tables_valid(self, text)
            self.assertEqual(text, render_markdown(result))

    def test_html_clean_repo(self):
        with _temp_dir() as root:
            write_workflow(root, CLEAN_WORKFLOW)
            result = analyze(root)

            markup = render_html(result)

            self.assertTrue(markup.startswith("<!DOCTYPE html>"))
            self.assertTrue(markup.strip().endswith("</html>"))
            self.assertIn('<html lang="en" data-theme="dark">', markup)
            self.assertIn('<meta charset="utf-8">', markup)
            self.assertIn(
                f"<title>RunnerLedger report — {html.escape(result.root)}</title>", markup
            )
            for item in (
                "<strong>100</strong>",
                "Grade A · Healthy",
                "no findings",
                "1</b> workflows",
                "12</b> rules evaluated",
                "0</b> findings",
                "No findings — your workflows are in good shape. 🎉",
                "No runtime data was collected for this report.",
                "static only",
                "CI",
                ".github/workflows/ci.yml",
                '<span class="trigger">push</span>',
            ):
                self.assertIn(item, markup)
            self.assertNotIn('id="findingSearch"', markup)
            self.assertNotIn('class="finding-tools"', markup)
            self.assertNotIn("Warnings and errors", markup)
            self.assertNotIn("<link", markup)
            self.assertNotIn("<script src=", markup)
            self.assertNotIn("@import", markup)
            parser = _assert_html_valid(self, markup)
            self.assertEqual(parser.ids.count("themeToggle"), 1)
            self.assertEqual(parser.ids.count("findings"), 1)
            self.assertEqual(markup, render_html(result))

    def test_html_populated_repo(self):
        with _temp_dir() as root:
            result = _populated_result(root)

            markup = render_html(result)

            self.assertTrue(markup.startswith("<!DOCTYPE html>"))
            self.assertTrue(markup.strip().endswith("</html>"))
            self.assertEqual(markup.count('<article class="finding '), 11)
            for item in (
                "60% static + 40% runtime",
                "11 of 11 shown",
                'data-filter="all"',
                'data-filter="high"',
                'data-filter="medium"',
                'data-filter="low"',
                "High (1)",
                "Medium (7)",
                "Low (3)",
                "Search rule, file, job…",
                "Workflow failure rate is high",
                "No concurrency group cancels superseded runs",
                "One job dominates billable minutes",
                "No findings match the current filter.",
                "<strong class=\"kpi-value\">10</strong>",
                "Runs analyzed",
                "Billable minutes",
                "Estimated cost",
                "Failure rate",
                "Re-run attempts",
                "40.0%",
                "4 extra attempts",
                "20.0m / 20.0m",
                "octo/messy",
                "Last 14 days",
                "Messy CI",
                "Warnings and errors",
                "⚠️ Synthetic warning",
                "❌ Synthetic error",
            ):
                self.assertIn(item, markup)
            for finding in result.findings:
                self.assertIn(finding.rule_id, markup)
            self.assertNotIn("Runtime data was not collected", markup)
            self.assertNotIn("<link", markup)
            self.assertNotIn("<script src=", markup)
            self.assertNotIn("@import", markup)
            parser = _assert_html_valid(self, markup)
            for required_id in (
                "themeToggle",
                "findingSearch",
                "findingList",
                "emptyState",
                "visibleCount",
                "findings",
            ):
                self.assertEqual(parser.ids.count(required_id), 1, required_id)
            self.assertEqual(markup, render_html(result))

    def test_html_escapes_user_controlled_content(self):
        payload = (
            '<script>window.pwned=1</script>'
            '<img src=x onerror="window.pwned=2">'
            ' & "double" \'single\''
        )
        finding = Finding(
            rule_id="RLXSS",
            severity="high",
            title=f"Title {payload}",
            workflow=f"wf-{payload}.yml",
            message=f"Message {payload}",
            suggestion=f"Fix {payload}",
            job=f"job-{payload}",
            step=3,
            evidence=f"Evidence {payload}",
            docs_url='https://example.invalid/docs?a=1&b="2"',
        )
        workflow = Workflow(
            path=f".github/workflows/{payload}.yml",
            name=f"Workflow {payload}",
            events={"push": {}},
            permissions={"contents": "read"},
            concurrency={"group": "ci"},
            jobs={},
        )
        runtime = build_runtime_summary(
            f"octo/{payload}",
            [_raw_run(1, name=f"Run {payload}", minutes=10)],
            {1: [_raw_job(1, name=f"Job {payload}", minutes=10)]},
            days=7,
        )
        result = AnalysisResult(
            root=f"/repo/{payload}",
            generated_at="2026-01-02T03:04:05Z",
            config=Config(),
            workflows=[workflow],
            findings=[finding],
            runtime=runtime,
            score=compute_score([finding], runtime),
            warnings=[f"Warning {payload}"],
            errors=[f"Error {payload}"],
        )

        markup = render_html(result)

        self.assertNotIn(payload, markup)
        self.assertNotIn("<img src=x onerror", markup)
        self.assertNotIn("<script>window.pwned", markup)
        values = [
            f"/repo/{payload}",
            f"Workflow {payload}",
            f"Title {payload}",
            f"Message {payload}",
            f"Fix {payload}",
            f"Evidence {payload}",
            f"Warning {payload}",
            f"Error {payload}",
            f"octo/{payload}",
            f"Run {payload}",
            f"Job {payload}",
            f"wf-{payload}.yml",
            f"job-{payload}",
        ]
        for value in values:
            self.assertIn(html.escape(value, quote=True), markup)
        root_escaped = html.escape(f"/repo/{payload}", quote=True)
        self.assertIn(f"<title>RunnerLedger report — {root_escaped}</title>", markup)
        self.assertIn(f"<h1>{root_escaped}</h1>", markup)
        self.assertIn(
            f"<h3>{html.escape(f'Title {payload}', quote=True)}</h3>", markup
        )
        self.assertIn(
            f'<p class="finding-msg">{html.escape(f"Message {payload}", quote=True)}</p>',
            markup,
        )
        self.assertIn(
            f'<pre class="evidence">{html.escape(f"Evidence {payload}", quote=True)}</pre>',
            markup,
        )
        self.assertIn(
            'href="https://example.invalid/docs?a=1&amp;b=&quot;2&quot;"', markup
        )
        self.assertIn(
            f'<code>{html.escape(f"octo/{payload}", quote=True)}</code>', markup
        )
        _assert_html_valid(self, markup)

    def test_renderers_require_score(self):
        result = AnalysisResult(
            root="x",
            generated_at="2026-01-02T03:04:05Z",
            config=Config(),
            workflows=[],
            findings=[],
            runtime=None,
            score=None,
        )
        for renderer in (render_terminal, render_markdown, render_html):
            with self.subTest(renderer=renderer.__name__):
                with self.assertRaisesRegex(ValueError, "score is required"):
                    renderer(result)

    def test_control_sequences_are_stripped_from_all_renderers(self):
        payload = (
            "safe\x1b[31mRED\x1b[0m"
            "\x1b]8;;https://example.invalid\x07link\x1b]8;;\x07"
            "\x00\x07\x9b31mend"
        )
        finding = Finding(
            rule_id="RLX",
            severity="medium",
            title="t",
            workflow="wf.yml",
            message=f"Message {payload}",
            suggestion=f"Fix {payload}",
            evidence=f"Evidence {payload}",
            job=f"job-{payload}",
        )
        workflow = Workflow(
            path=".github/workflows/wf.yml",
            name=f"Workflow {payload}",
            events={"push": {}},
            permissions={"contents": "read"},
            concurrency={"group": "ci"},
            jobs={},
        )
        result = AnalysisResult(
            root=f"/repo/{payload}",
            generated_at="2026-01-02T03:04:05Z",
            config=Config(),
            workflows=[workflow],
            findings=[finding],
            runtime=None,
            score=compute_score([finding], None),
            warnings=[f"Warning {payload}"],
        )

        outputs = {
            "terminal": render_terminal(result, color=False),
            "markdown": render_markdown(result),
            "html": render_html(result),
        }
        for name, output in outputs.items():
            with self.subTest(renderer=name):
                for forbidden in ("\x1b", "\x07", "\x00", "\x9b"):
                    self.assertNotIn(forbidden, output)
                self.assertIn("RED", output)
                self.assertIn("link", output)
        self.assertEqual(clean_text("a\x1b[1mb\x1b[0m\x07c"), "abc")
        self.assertEqual(clean_text("a\x00b", multiline=True), "ab")
        self.assertEqual(clean_text("a\r\nb\tc", multiline=True), "a\nb\tc")

    def test_empty_data_edge_cases(self):
        result = _empty_result()

        terminal = render_terminal(result)
        self.assertIn("Workflows 0   Findings 0   Rules 12", terminal)
        self.assertIn("FINDINGS · 0 total", terminal)
        self.assertIn("No findings. Nice work — keep the workflows boring.", terminal)
        self.assertIn("Runtime not analyzed.", terminal)

        markdown = render_markdown(result)
        self.assertIn("| Workflows scanned | 0 |", markdown)
        self.assertIn("## Findings (0)", markdown)
        self.assertIn("No findings — your workflows are in good shape. 🎉", markdown)
        self.assertIn("_No workflow files found under `.github/workflows`._", markdown)
        self.assertIn("Runtime data was not collected.", markdown)
        self.assertNotIn("## Warnings and errors", markdown)
        _assert_markdown_tables_valid(self, markdown)

        markup = render_html(result)
        self.assertIn("0</b> workflows", markup)
        self.assertIn("no findings", markup)
        self.assertIn("No findings — your workflows are in good shape. 🎉", markup)
        self.assertIn("No runtime data was collected for this report.", markup)
        self.assertIn(
            "No workflow files were found under <code>.github/workflows</code>.",
            markup,
        )
        self.assertNotIn('id="findingSearch"', markup)
        self.assertNotIn("Warnings and errors", markup)
        parser = _assert_html_valid(self, markup)
        self.assertEqual(set(parser.ids), {"themeToggle", "findings"})

    def test_empty_runtime_summary(self):
        runtime = build_runtime_summary("octo/empty", [], {})
        result = _empty_result(runtime=runtime)

        terminal = render_terminal(result)
        self.assertIn("Runtime 0 runs · 0 min · $0.00", terminal)
        self.assertIn(
            "No workflow runs were found in the selected window.", terminal
        )
        self.assertNotIn("Runtime not analyzed.", terminal)

        markdown = render_markdown(result)
        for item in (
            "| Runs analyzed | 0 (0 completed) |",
            "| Failed runs | 0 (0.0%) |",
            "| Re-run attempts | 0 runs / 0 extra attempts |",
            "| Jobs analyzed | 0 (0 failed) |",
            "| Billable minutes | 0.0 |",
            "| Estimated cost | $0.00 |",
            "| Failed-job minutes | 0.0 ($0.00) |",
            "| Median / p95 run duration | — / — |",
            "| Linux | 0.0 | $0.00 |",
            "_No workflow runs found._",
            "_No completed jobs found._",
        ):
            self.assertIn(item, markdown)
        _assert_markdown_tables_valid(self, markdown)

        markup = render_html(result)
        for item in (
            "No workflow runs were found in the selected window.",
            "No completed jobs were found.",
            "static only",
            '<strong class="kpi-value">0</strong>',
            "$0.00",
            "0.0%",
            "— / —",
        ):
            self.assertIn(item, markup)
        self.assertNotIn("No runtime data was collected", markup)
        _assert_html_valid(self, markup)


if __name__ == "__main__":
    unittest.main()
