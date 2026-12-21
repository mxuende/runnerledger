# RunnerLedger

**A maintainer-first ledger for GitHub Actions.** Find wasted runner minutes, fragile workflows, and cost-saving fixes — from the YAML in your repo to the runner data behind recent runs.

[![CI](https://github.com/mxuende/runnerledger/actions/workflows/ci.yml/badge.svg)](https://github.com/mxuende/runnerledger/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![No telemetry](https://img.shields.io/badge/telemetry-none-brightgreen)](SECURITY.md)
[![Status: alpha](https://img.shields.io/badge/status-alpha-orange)](#project-status)

RunnerLedger is a small, dependency-light CLI for maintainers. It audits the `.yml` and `.yaml` files directly under `.github/workflows/` against 12 conservative static rules. Optionally, it pulls recent workflow runs and jobs from the GitHub API (read-only) and turns that job data into estimated billable minutes, failure rates, retries, slow jobs, and six runtime findings. Everything rolls up into a transparent heuristic 0–100 CI health score and a self-contained HTML dashboard you can publish with GitHub Pages.

No SaaS account. No telemetry. No workflow writes. No tokens required for static analysis.

![RunnerLedger HTML dashboard for the synthetic demo repository: 56/100, grade D, 20 findings](assets/dashboard.png)

*Screenshot of the generated HTML report for the synthetic `examples/demo-repo` fixture (static mode): 2 intentionally flawed workflows, 20 findings, 56/100 grade D. This is demo data, not a real customer or a savings claim. A live copy is hosted at [mxuende.github.io/runnerledger](https://mxuende.github.io/runnerledger/).*

## Why another Actions linter?

Most workflow linters stop at YAML hygiene. RunnerLedger connects workflow configuration to the runner minutes it can waste and the estimated list-price cost of recent runs:

- **Actionable, not noisy** — every finding names the workflow, job and step, explains the cost or risk, and suggests a concrete fix.
- **Static + runtime in one ledger** — 12 static rules (`RL000`, `RL101`–`RL111`) plus 6 runtime rules (`RT201`–`RT206`).
- **Transparent scoring** — the formula is published in [docs/rules.md](docs/rules.md); per-rule deductions are capped so one rule cannot dominate.
- **Read-only by construction** — static mode only reads files. Runtime mode only issues HTTP GET requests and caches responses locally.
- **CI-ready** — terminal, Markdown, JSON and HTML output; `--fail-under` threshold; a composite GitHub Action.
- **Small footprint** — Python 3.11+, one runtime dependency (PyYAML), standard-library HTTP.

## Quick start

Install from a checkout (the repository's release workflow builds distributions and creates a GitHub release; it does not publish to PyPI):

```bash
git clone https://github.com/mxuende/runnerledger.git
cd runnerledger
python -m pip install -e .

runnerledger scan . --no-color
runnerledger scan . --format html -o report.html
runnerledger scan . --runtime owner/repo --format markdown -o ci-report.md
runnerledger rules
```

Without installing, from the repository root (with PyYAML available to Python):

```bash
PYTHONPATH=src python -m runnerledger scan .
```

On Windows PowerShell, set `$env:PYTHONPATH = "src"` before the same command.

Example output from a self-scan of this repository (timestamp elided):

```text
RunnerLedger v0.1.0  ·  CI health report
Repository  /path/to/runnerledger
Generated   <UTC timestamp>
────────────────────────────────────────────────────────────────
  HEALTH SCORE   100 / 100   Grade A · Healthy
  ████████████████████
  Static hygiene 100/100. Add runtime data with --runtime for the full score.
  Workflow hygiene   100.0/100  0 static findings; -0.0 points after per-rule caps

  Workflows 3   Findings 0   Rules 12
────────────────────────────────────────────────────────────────
FINDINGS · 0 total
  No findings. Nice work — keep the workflows boring.

Runtime not analyzed. Add --runtime owner/repo for billable minutes, cost and failure signals.
────────────────────────────────────────────────────────────────
Estimates use standard GitHub-hosted runner rates (configurable in .runnerledger.toml).
```

The included `examples/demo-repo` fixture is deliberately unhealthy: `runnerledger scan examples/demo-repo --no-color` reports 2 workflows, 20 findings, and 56/100 (grade D).

## CLI

| Command | What it does |
| --- | --- |
| `runnerledger scan [path]` | Audit workflows in `path` (default `.`). |
| `runnerledger scan . --config FILE` | Use an explicit TOML config instead of `<path>/.runnerledger.toml`. |
| `runnerledger scan . --runtime OWNER/REPO` | Add read-only runtime/cost analysis from GitHub. |
| `runnerledger scan . --format json` | Machine-readable report (schema `1.0`). |
| `runnerledger scan . --format markdown -o report.md` | Markdown report for PRs or docs. |
| `runnerledger scan . --html report.html` | Also write a self-contained HTML dashboard alongside the primary report. |
| `runnerledger scan . --fail-under 80` | Exit `1` when the health score is below the threshold (overrides config). |
| `runnerledger scan . --ignore-rule RL105` | Ignore a rule ID (repeatable; adds to configured ignore list). |
| `runnerledger scan . --days 30 --max-runs 100 --max-workers 4` | Set the runtime window, run cap, and concurrent job requests (1–16). |
| `runnerledger scan . --token TOKEN` | Supply a GitHub token; falls back to `GITHUB_TOKEN`, then `GH_TOKEN`. |
| `runnerledger scan . --no-cache` | Disable GitHub API response cache reads and writes. |
| `runnerledger scan . --no-color` | Disable ANSI colors in terminal output. |
| `runnerledger scan . --quiet` | Suppress progress and status messages on stderr (the report is still emitted). |
| `runnerledger scan . --runtime OWNER/REPO --allow-runtime-failure` | Emit the static-only report and exit `0`/`1` by threshold when runtime analysis fails, instead of exiting `2`. |
| `runnerledger init [path] [--force]` | Write a starter config into a directory (or to an explicit `.toml` path); `--force` overwrites. |
| `runnerledger rules [--format json] [--category cost]` | List the built-in static rule catalog. |
| `runnerledger version` or `runnerledger --version` | Print the version. |

Exit codes: `0` success (including a score at or above threshold), `1` score below threshold or `init` refused to overwrite, `2` invalid arguments/config, missing or unreadable repository path, report write failure, or runtime analysis failure.

When runtime analysis fails, the scan still writes the static-only report and records `Runtime analysis skipped: ...` in `errors`. It prints a warning on stderr unless `--quiet` is set, and exits `2` so CI does not silently treat incomplete runtime data as a passing run. Pass `--allow-runtime-failure` to downgrade this to a warning and let the exit status follow the score threshold. A missing repository path, config error, or invalid CLI value exits `2` without emitting a report.

## Rules

### Static rules

| ID | Weight | Severity | What it flags |
| --- | ---: | --- | --- |
| `RL000` | 10 | high | Workflow YAML is invalid, unreadable, or not a mapping. |
| `RL101` | 5 | medium | No top-level `concurrency` group for a workflow on a supported trigger. |
| `RL102` | 4 | medium | Dependencies are installed without a detected cache. |
| `RL103` | 2 | low | `push` and `pull_request` both trigger the workflow. |
| `RL104` | 3 | medium | Regular job omits `timeout-minutes` (any declared value, including an expression, counts as set). |
| `RL105` | 1 | low/medium | Action reference has no `@` (medium) or is not a full 40-character commit SHA (low). |
| `RL106` | 2 | medium | Estimated matrix size is greater than 12 jobs. |
| `RL107` | 1 | low/info | Non-self-hosted job uses macOS (10×) or Windows (2×) runners relative to Linux. |
| `RL108` | 2 | medium/low | `actions/cache` key is missing or does not contain `hashFiles(`. |
| `RL109` | 0.5 | low/info | `actions/upload-artifact` `retention-days` is unset or an integer greater than 14. |
| `RL110` | 3 | medium | Neither the workflow nor a job declares `permissions`. |
| `RL111` | 6 | critical | `pull_request_target` executes or checks out PR-controlled code. |

Static rules are pattern-based heuristics. `RL105` flags any non-local, non-Docker action reference that lacks `@` or whose ref is not a full 40-character hex SHA; the SHA's existence and origin are not verified. `RL108` treats any `hashFiles(` expression as sufficient. `RL110` checks whether `permissions` is declared, not whether its scopes are least-privilege. `RL111` expands `${{ env.NAME }}` indirection up to eight levels across workflow, job and step `env`, but remains text matching rather than taint analysis. See [docs/rules.md](docs/rules.md) for exact triggers and fixes.

### Runtime rules

Runtime rules are evaluated only when `--runtime` is given and data is available. Minutes and USD below are estimates from API job data and configured rates.

| ID | Weight | Fires when |
| --- | ---: | --- |
| `RT201` | 4 | ≥10 completed runs and failure rate ≥20% (high at ≥35%). |
| `RT202` | 3 | ≥3 runs have `run_attempt > 1`, and those runs are ≥5% of analyzed runs. |
| `RT203` | 2 | ≥60 estimated billable minutes and the top workflow is ≥40% of them (medium at ≥60%). |
| `RT204` | 1 | The top job is ≥25% of estimated billable minutes and ≥30 minutes. |
| `RT205` | 2 | ≥5 completed runs and a workflow's p95 duration is ≥30 minutes (up to 3 workflows reported). |
| `RT206` | 3 | ≥30 estimated billable minutes, failed jobs are ≥15% of them, and failed jobs used ≥30 minutes. |

Full trigger conditions, accounting and fix examples: [docs/rules.md](docs/rules.md).

## Scoring

Static score starts at 100. Each static finding deducts its rule weight, but each rule's total deduction is capped at `2 × weight`:

```text
static_score = round(max(0, 100 - Σ min(sum(weights for rule), 2 × weight(rule))), 1)
```

Runtime findings do not reduce `static_score`; they affect the score through `runtime_score`. When `--runtime` produced a summary with at least one analyzed run (`runs_analyzed > 0`) and no job fetch failed (`runtime.partial == false`):

```text
failure_rate = failed_runs / completed_runs              # 0 when completed_runs == 0
retry_ratio = retry_runs / max(1, runs_analyzed)
top_workflow_share = top workflow billable minutes / total billable minutes

runtime_score = round(max(0, 100
  - min(25, failure_rate × 50)
  - min(15, retry_ratio × 40)
  - min(10, max(0, top_workflow_share - 0.40) × 25)     # concentration only when billable_minutes ≥ 60
), 1)

overall = round(static_score × 0.6 + runtime_score × 0.4)
```

Without complete runtime data (no `--runtime`, a skipped runtime fetch, zero analyzed runs, or a partial fetch where at least one job list could not be retrieved), `runtime_score` is `null` and `overall = round(static_score)`. Partial summaries still appear in the report and runtime findings are still evaluated on the jobs that were collected. Grades: A ≥ 90 (Healthy), B ≥ 80 (Solid), C ≥ 65 (Needs attention), D ≥ 50 (At risk), F < 50 (Critical).

Runtime figures are estimates, not a billing statement. For each completed, non-skipped job, billable minutes are `max(1, ceil(duration_seconds / 60))` and cost is minutes × the configured rate for the inferred OS. OS inference checks runner labels: containing `macos` or starting with `mac` → macOS; containing `windows` → Windows; everything else → Linux. Defaults are standard GitHub-hosted list rates: Linux `$0.008`, Windows `$0.016`, macOS `$0.08` per minute. Public repositories may have standard-hosted minutes included at no charge; self-hosted runners, larger runners, spending plans, discounts, and partial or cancelled jobs are not modeled. Override `[rates]` if your rates differ.

## Configuration

Create `.runnerledger.toml` with `runnerledger init .` (or point `--config FILE` at another file). The starter config written by `init` is:

```toml
[scan]
days = 30
max_runs = 100
max_workers = 4
ignore_workflows = []
ignore_rules = []
cache_dir = ".runnerledger/cache"

[rates]
linux = 0.008
windows = 0.016
macos = 0.08

[thresholds]
min_score = 70
```

Without a config file, the built-in defaults match these values except `thresholds.min_score` is unset (`None`), so a score does not fail the command unless `--fail-under` is given or a configured `min_score` is set. `runnerledger init .` writes `min_score = 70`.

- `scan.days` and `scan.max_runs` are positive integers; `scan.max_workers` is 1–16.
- `scan.ignore_workflows` holds `fnmatch` globs checked against each workflow's relative path and basename.
- `scan.ignore_rules` accepts static or runtime rule IDs.
- `scan.cache_dir` is a path string; a relative path is resolved from the current working directory, not necessarily the scan root. `--no-cache` disables the cache.
- `[rates]` values are non-negative USD per minute for `linux`, `windows` and `macos`.
- `[thresholds].min_score` is an integer from 0 to 100.

CLI flags override config for `days`, `max_runs`, `max_workers` and `--fail-under`; `--ignore-rule` adds to (not replaces) `ignore_rules`. Tokens come only from `--token` or the `GITHUB_TOKEN` / `GH_TOKEN` environment variables.

## GitHub Action

```yaml
name: CI health
on:
  pull_request:
  push:
    branches: [main]
concurrency:
  group: ci-health-${{ github.ref }}
  cancel-in-progress: true
permissions:
  contents: read
jobs:
  runnerledger:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b # v5.6.0
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: pyproject.toml
      - uses: mxuende/runnerledger@v0.1.0
        with:
          path: .
          format: markdown
          output: runnerledger-report.md
          fail-under: "80"
```

Inputs: `path` (default `.`), `format` (`terminal`, `markdown`, `json`, `html`; default `terminal`), `output` (optional file path), `fail-under` (optional 0–100), `runtime` (`owner/repo`), and `token`. The Action installs RunnerLedger from its own `GITHUB_ACTION_PATH` with `pip` and always passes `--no-color`.

If `token` is omitted, the Action passes no `--token`, so the CLI falls back to `GITHUB_TOKEN` or `GH_TOKEN` if either is present in the environment. The Action does not automatically inject `${{ github.token }}`; pass `token: ${{ github.token }}` explicitly when you want authenticated runtime analysis. For fork PRs, runtime mode should receive only a read-only token and must not receive secrets.

## JSON schema (v1.0)

Top-level keys: `schema_version`, `tool`, `generated_at`, `repository`, `config`, `summary`, `score`, `workflows`, `findings`, `runtime`, `runtime_findings`, `warnings`, `errors`.

- `summary`: `score`, `grade`, `grade_label`, `workflows`, `findings`, `severity_counts`, `rules`, `runtime_available`, `runtime_complete`. `rules` is the count of built-in static rules (12), even when runtime rules produce findings. `runtime_complete` is true only when a runtime summary is present, has at least one analyzed run, is not partial, and no runtime error was recorded.
- `score`: `score`, `grade`, `grade_label`, `static_score`, `runtime_score`, `components`, `summary`.
- `findings[]`: static and runtime findings after `ignore_rules` filtering, with `rule_id`, `severity`, `title`, `workflow`, `message`, `suggestion`, `job`, `step`, `evidence`, `docs_url`, `weight`, `category`.
- `runtime`: full `RuntimeSummary` or `null`. When present it includes `repo`, `window_days`, `generated_at`, `runs_analyzed`, `completed_runs`, `failed_runs`, `cancelled_runs`, `retry_runs`, `rerun_attempts`, `jobs_analyzed`, `failed_jobs`, `billable_minutes`, `billable_usd`, `failed_billable_minutes`, `failed_billable_usd`, `by_os`, `median_duration_seconds`, `p95_duration_seconds`, `failure_rate`, `workflows`, `jobs`, `warnings`, and `partial`. `partial` is true when at least one run's job list could not be fetched.
- `runtime_findings[]`: runtime findings after `ignore_rules` filtering.
- `warnings` / `errors`: diagnostics. A top-level runtime API or parse failure appears in `errors` and leaves `runtime` as `null`; the static-only report is still written and the CLI exits `2` unless `--allow-runtime-failure` is given. Missing paths, config errors and invalid CLI values are fatal CLI errors (`exit 2`) with no report.

## Design principles

1. **Read-only and local-first.** Static analysis reads YAML only. Runtime mode uses GET requests to `api.github.com` and a local JSON cache. Tokens are sent only in the `Authorization` header to the configured API base URL and are never written to reports, caches or logs.
2. **Explain every point.** Each deduction maps to a rule, a job/step where applicable, and a fix.
3. **Conservative, explicit heuristics.** Rules prefer a missed optimization over noise, but they are pattern-based and can miss issues or flag suspicious patterns; [docs/rules.md](docs/rules.md) documents the exact triggers.
4. **Deterministic ordering.** Findings are sorted by severity, rule ID, workflow, job and step. Rendered reports are reproducible for the same analysis data except timestamps; warning order from concurrent runtime job fetches can vary.
5. **No lock-in.** Standard library + PyYAML; reports are plain files.
6. **Untrusted metadata stays data.** Terminal, Markdown and HTML renderers strip ANSI/OSC escape sequences and non-printable control characters from workflow-derived strings before escaping or layout.

## Project status

`v0.1.0` is an early alpha for a new project with no adoption metrics to report. The repository is public at [github.com/mxuende/runnerledger](https://github.com/mxuende/runnerledger); the CI workflow runs the unit tests on Python 3.11–3.13 and self-scans this repository. The first public CI run is green at [actions/runs/50777392011](https://github.com/mxuende/runnerledger/actions/runs/50777392011), and the generated synthetic demo is hosted at [mxuende.github.io/runnerledger](https://mxuende.github.io/runnerledger/). Local verification is recorded in [docs/verification.md](docs/verification.md). These are self-checks, not evidence of adoption.

### Status and limitations

- **Static analysis is heuristic.** It reads workflow YAML only. It does not evaluate expressions, fetch reusable workflows or composite actions from other repositories, or inspect organization rulesets. Rules such as `RL105`, `RL108` and `RL111` use the limited patterns described in [docs/rules.md](docs/rules.md); this is not a full security audit.
- **Runtime cost estimates depend on API data and rates.** They require a successful read-only GitHub API fetch of runs and jobs for the selected repository and window, are subject to rate limits and pagination caps, and use configurable standard GitHub-hosted list prices. They are not a billing statement: self-hosted runners, larger runners, included minutes, spending plans, discounts and partial/cancelled jobs are not modeled.
- **Not implemented yet:** SARIF output, baseline/comparison mode, a GitHub App, and automatic fix PRs. See [docs/roadmap.md](docs/roadmap.md) and [CHANGELOG.md](CHANGELOG.md).

## Contributing

Issues and PRs are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) first. Security reports: [SECURITY.md](SECURITY.md).

## License

MIT © 2026 mxuende. See [LICENSE](LICENSE).
