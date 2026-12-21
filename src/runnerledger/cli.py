"""Command-line interface for RunnerLedger."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .analyze import analyze, result_to_dict
from .config import ConfigError, load_config
from .render_html import render_html
from .render_markdown import render_markdown
from .render_terminal import render_terminal
from .rules import rule_catalog

STARTER_CONFIG = """\
# RunnerLedger configuration — all values are optional.

[scan]
days = 30
max_runs = 100
max_workers = 4
ignore_workflows = []
ignore_rules = []
cache_dir = ".runnerledger/cache"

[rates]
# Standard GitHub-hosted runner prices in USD per minute.
linux = 0.008
windows = 0.016
macos = 0.08

[thresholds]
# Fail `runnerledger scan --fail-under N` when the health score is below N.
min_score = 70
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="runnerledger",
        description="Maintainer-first ledger for GitHub Actions: find wasted minutes, fragile workflows and cost-saving fixes.",
        epilog=(
            "Examples:\n"
            "  runnerledger scan .\n"
            "  runnerledger scan . --runtime owner/repo --format markdown -o ci-report.md\n"
            "  runnerledger scan . --format html -o report.html\n"
            "  runnerledger rules\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"runnerledger {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    scan = subparsers.add_parser(
        "scan",
        help="Analyze a repository's GitHub Actions workflows.",
        description="Run static workflow rules and, optionally, read-only runtime analysis via the GitHub API.",
    )
    scan.add_argument("path", nargs="?", default=".", help="Repository path to scan (default: current directory).")
    scan.add_argument("--config", type=Path, metavar="FILE", help="Path to a .runnerledger.toml config file.")
    scan.add_argument(
        "--format",
        choices=("terminal", "markdown", "json", "html"),
        default="terminal",
        help="Report format written to stdout or --output (default: terminal).",
    )
    scan.add_argument("-o", "--output", type=Path, metavar="FILE", help="Write the report to a file instead of stdout.")
    scan.add_argument(
        "--html",
        type=Path,
        metavar="FILE",
        help="Also write a self-contained HTML dashboard to this path.",
    )
    scan.add_argument(
        "--runtime",
        metavar="OWNER/REPO",
        help="Fetch recent workflow runs and jobs from GitHub (read-only GET requests).",
    )
    scan.add_argument("--days", type=int, help="Runtime window in days (default: config value or 30).")
    scan.add_argument("--max-runs", type=int, help="Maximum workflow runs to inspect (default: config value or 100).")
    scan.add_argument("--max-workers", type=int, help="Concurrent GitHub job requests, 1-16 (default: 4).")
    scan.add_argument("--token", help="GitHub token; defaults to GITHUB_TOKEN or GH_TOKEN.")
    scan.add_argument("--no-color", action="store_true", help="Disable ANSI colors in terminal output.")
    scan.add_argument("--quiet", action="store_true", help="Suppress progress messages on stderr.")
    scan.add_argument(
        "--fail-under",
        type=int,
        metavar="N",
        help="Exit with code 1 when the health score is below N (overrides config thresholds.min_score).",
    )
    scan.add_argument(
        "--ignore-rule",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Ignore a rule id (repeatable), e.g. --ignore-rule RL105.",
    )
    scan.add_argument("--no-cache", action="store_true", help="Disable the GitHub API response cache.")
    scan.add_argument(
        "--allow-runtime-failure",
        action="store_true",
        help="Exit normally (static-only report) when runtime data cannot be fetched; default is exit code 2.",
    )

    init = subparsers.add_parser("init", help="Write a starter .runnerledger.toml.")
    init.add_argument("path", nargs="?", default=".", type=Path, help="Directory to write the config into.")
    init.add_argument("--force", action="store_true", help="Overwrite an existing config file.")

    rules = subparsers.add_parser("rules", help="List the built-in rule catalog.")
    rules.add_argument("--format", choices=("terminal", "json"), default="terminal", help="Output format.")
    rules.add_argument("--category", help="Only show rules in this category.")

    subparsers.add_parser("version", help="Print the RunnerLedger version.")
    return parser


def _configure_stdout() -> None:
    """Use UTF-8 on stdout when the host console allows it."""

    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


def _write_output(text: str, output: Path | None) -> None:
    if output is None:
        _configure_stdout()
        sys.stdout.write(text.rstrip("\n") + "\n")
        return
    output = output.expanduser()
    if output.parent and str(output.parent) not in ("", "."):
        output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def _cmd_scan(args: argparse.Namespace) -> int:
    parser = build_parser()
    for name in ("days", "max_runs"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name.replace('_', '-')} must be >= 1.")
    if args.max_workers is not None and not 1 <= args.max_workers <= 16:
        parser.error("--max-workers must be between 1 and 16.")
    if args.fail_under is not None and not 0 <= args.fail_under <= 100:
        parser.error("--fail-under must be between 0 and 100.")

    root = Path(args.path).expanduser()
    try:
        config = load_config(args.config, root)
    except ConfigError as exc:
        print(f"runnerledger: config error: {exc}", file=sys.stderr)
        return 2

    if args.ignore_rule:
        config.ignore_rules = sorted(set(config.ignore_rules) | set(args.ignore_rule))
    if args.no_cache:
        config.cache_dir = None

    progress = None
    if args.runtime and not args.quiet:
        state = {"total": 0}

        def progress(done: int, total: int) -> None:  # type: ignore[misc]
            state["total"] = total
            end = "\n" if done >= total else ""
            print(
                f"\rFetching job data from GitHub: {done}/{total} runs",
                end=end,
                file=sys.stderr,
                flush=True,
            )

    result = analyze(
        root,
        config=config,
        runtime_repo=args.runtime,
        days=args.days,
        max_runs=args.max_runs,
        max_workers=args.max_workers,
        token=args.token,
        progress=progress,
    )
    if not root.is_dir():
        for error in result.errors:
            print(f"runnerledger: {error}", file=sys.stderr)
        return 2
    if result.runtime_error and not args.quiet:
        print(f"runnerledger: warning: {result.runtime_error}", file=sys.stderr)

    if args.format == "terminal":
        rendered = render_terminal(
            result, color=not args.no_color and args.output is None and sys.stdout.isatty()
        )
    elif args.format == "markdown":
        rendered = render_markdown(result)
    elif args.format == "html":
        rendered = render_html(result)
    else:
        rendered = json.dumps(result_to_dict(result), indent=2, ensure_ascii=False)

    try:
        _write_output(rendered, args.output)
        if args.output is not None and not args.quiet:
            print(f"Wrote {args.format} report to {args.output}", file=sys.stderr)
        if args.html is not None:
            _write_output(render_html(result), args.html)
            if not args.quiet:
                print(f"Wrote HTML dashboard to {args.html}", file=sys.stderr)
    except OSError as exc:
        print(f"runnerledger: could not write report: {exc}", file=sys.stderr)
        return 2

    if result.runtime_error and not args.allow_runtime_failure:
        if not args.quiet:
            print(
                "runnerledger: runtime analysis failed; the report contains static findings only. "
                "Pass --allow-runtime-failure to treat this as non-fatal.",
                file=sys.stderr,
            )
        return 2

    threshold = args.fail_under if args.fail_under is not None else config.min_score
    if threshold is not None and result.score is not None and result.score.score < threshold:
        if not args.quiet:
            print(
                f"runnerledger: health score {result.score.score} is below threshold {threshold}.",
                file=sys.stderr,
            )
        return 1
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    target = args.path.expanduser()
    if target.suffix.lower() == ".toml":
        config_path = target
    else:
        config_path = target / ".runnerledger.toml"
    if config_path.exists() and not args.force:
        print(f"runnerledger: {config_path} already exists (use --force to overwrite).", file=sys.stderr)
        return 1
    try:
        if config_path.parent and str(config_path.parent) not in ("", "."):
            config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(STARTER_CONFIG, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"runnerledger: could not write {config_path}: {exc}", file=sys.stderr)
        return 2
    print(f"Created {config_path}")
    print("Next: runnerledger scan . --runtime owner/repo")
    return 0


def _cmd_rules(args: argparse.Namespace) -> int:
    catalog = rule_catalog()
    if args.category:
        catalog = [rule for rule in catalog if rule["category"] == args.category]
    if args.format == "json":
        _write_output(json.dumps(catalog, indent=2, ensure_ascii=False), None)
        return 0
    if not catalog:
        print("No rules found.")
        return 0
    _configure_stdout()
    print(f"{'ID':<7} {'Category':<12} {'Weight':>6}  Title")
    print(f"{'-' * 7} {'-' * 12} {'-' * 6}  {'-' * 48}")
    for rule in catalog:
        print(f"{rule['id']:<7} {rule['category']:<12} {rule['weight']:>6}  {rule['title']}")
    print(f"\n{len(catalog)} rules · docs: https://github.com/mxuende/runnerledger/blob/main/docs/rules.md")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _cmd_scan(args)
    if args.command == "init":
        return _cmd_init(args)
    if args.command == "rules":
        return _cmd_rules(args)
    if args.command == "version":
        print(f"runnerledger {__version__}")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
