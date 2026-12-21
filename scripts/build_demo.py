"""Regenerate the public demo report from examples/demo-repo.

The demo repository is intentionally imperfect so every report format can be
inspected without touching real workflows. Output is deterministic apart from
the generated timestamp.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
if (ROOT / ".deps").is_dir():
    sys.path.insert(0, str(ROOT / ".deps"))

from runnerledger.analyze import analyze, result_to_dict  # noqa: E402
from runnerledger.render_html import render_html  # noqa: E402
from runnerledger.render_markdown import render_markdown  # noqa: E402
from runnerledger.render_terminal import render_terminal  # noqa: E402


def main() -> int:
    root = ROOT / "examples" / "demo-repo"
    result = analyze(root)
    # Keep the published report portable instead of exposing a local checkout path.
    result.root = "examples/demo-repo"
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)

    (docs / "index.html").write_text(render_html(result), encoding="utf-8", newline="\n")
    (docs / "demo-report.html").write_text(render_html(result), encoding="utf-8", newline="\n")
    (docs / "demo-report.md").write_text(render_markdown(result) + "\n", encoding="utf-8", newline="\n")
    (docs / "demo-report.json").write_text(
        json.dumps(result_to_dict(result), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (docs / "demo-report.txt").write_text(
        render_terminal(result, color=False, max_findings=50) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    assert result.score is not None
    print(
        f"Demo report: {result.workflow_count} workflows, {result.finding_count} findings, "
        f"score {result.score.score}/100 ({result.score.grade})."
    )
    for error in result.errors:
        print(f"error: {error}", file=sys.stderr)
    return 0 if not result.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
