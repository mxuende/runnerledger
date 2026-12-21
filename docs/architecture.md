# Architecture

RunnerLedger is a Python package with a thin CLI and four renderers. Data flows in one direction:

```text
.github/workflows/*.yml ──► workflows.py ──► rules.py ──┐
                                                        ├─► analyze.py ─► scoring.py ─► render_*.py
GitHub REST API (GET) ──► github.py ──► runtime.py ─────┘        │
                                                               └─► result_to_dict() (JSON)
```

## Modules

| Module | Responsibility |
| --- | --- |
| `workflows.py` | Load YAML with `safe_load`, normalize GitHub's `on` key (PyYAML parses unquoted `on` as boolean `True`), runs-on, concurrency, jobs and steps. Unreadable/invalid files become a `Workflow` with `parse_error` rather than crashing. Only `.yml`/`.yaml` files directly under `.github/workflows/` are read. |
| `models.py` | Dataclasses `Step`, `Job`, `Workflow`, `Finding`; severity ordering and deterministic sort key (severity, rule ID, workflow, job, step). |
| `rules.py` | Rule registry (`RuleSpec`) and 12 static checks. `run_rules()` fills rule metadata and sorts findings. `rule_catalog()` powers `runnerledger rules`. |
| `config.py` | TOML config (stdlib `tomllib`), defaults, validation and `ConfigError`. |
| `github.py` | Minimal read-only GitHub REST client using `urllib.request`: repo parsing, GET-only requests, error mapping, rate-limit handling, optional local JSON cache. |
| `runtime.py` | Convert raw runs/jobs to records, aggregate per workflow/job/OS, estimate billable minutes and USD, and generate runtime findings `RT201`–`RT206`. |
| `scoring.py` | Static/runtime penalties, weighted overall score, grade and component breakdown. |
| `analyze.py` | Orchestrate config, workflow loading, static rules, optional runtime fetch, scoring, warnings/errors, and JSON serialization (`result_to_dict`). |
| `render_terminal.py` | Human-readable terminal report with optional ANSI color and a findings limit. |
| `render_markdown.py` | Standalone Markdown report (tables, findings, runtime section). |
| `render_html.py` | Self-contained HTML dashboard with inline CSS and a small inline script for theme toggle, filtering and search; no external scripts or assets. |
| `cli.py` | `argparse` interface, input validation, config merging, exit codes, file/stdout output. |

## Analysis pipeline

1. `load_config` reads an explicit `--config`, else `<root>/.runnerledger.toml`, else defaults. A missing explicit config is a `ConfigError`; a missing default config falls back to built-in defaults.
2. `load_workflows` reads sorted `.yml`/`.yaml` files from `<root>/.github/workflows`, applying `ignore_workflows` globs against the relative path and basename. Invalid YAML becomes a workflow with `parse_error`, which static rules other than `RL000` skip.
3. `run_rules` evaluates every non-ignored static rule on every workflow. Findings are sorted most severe first.
4. If `--runtime owner/repo` is given, `fetch_runtime_summary` lists runs in the window (paginated, capped by `max_runs` and at most 10 pages of 100 runs), then fetches jobs per run with a bounded thread pool (1–16 workers). Each run's jobs are capped at 5 pages of 100 jobs. A failed job fetch becomes a warning, contributes no jobs for that run, and sets `runtime.partial = true`; the report still renders the partial summary and evaluates runtime rules on collected jobs, but runtime scoring is withheld. A top-level runtime `GitHubError`/`ValueError` is caught by `analyze`, recorded in `errors` as `Runtime analysis skipped: ...`, and leaves `runtime` as `null`; the static report is still produced.
5. `runtime_findings` derives RT findings; `analyze` filters them through `ignore_rules` for the JSON `runtime_findings` list. Filtered runtime findings are also removed from `findings`.
6. `compute_score` combines static findings and the runtime summary only when it is present, has `runs_analyzed > 0`, and is not `partial`. With no runtime data, zero analyzed runs, or incomplete job data, `runtime_score` is `null` and the overall score is the rounded static score. See [rules.md](rules.md#scoring) for the exact formula.
7. A renderer turns `AnalysisResult` into terminal/Markdown/HTML/JSON. `--html FILE` writes an additional HTML report alongside the primary output.

`runnerledger scan` validates CLI values first; invalid values exit `2`. A missing or unreadable repository path, config error, or report write failure exits `2`. A top-level runtime fetch error writes the static-only report and exits `2` unless `--allow-runtime-failure` is passed; with that flag the exit status follows the score threshold.

## Runtime accounting

- A run's duration is `updated_at - run_started_at` (falling back to `created_at`), clamped at zero. Percentiles use linear interpolation over completed-run durations (`median` = p50, `p95` = p95).
- Only jobs with `status == "completed"` and a conclusion other than `skipped` enter job aggregates. A job's duration is `completed_at - started_at`, clamped at zero.
- Estimated billable minutes are computed **per job** as `max(1, ceil(duration_seconds / 60))`, including a 1-minute minimum even for a zero-duration job. Estimated cost is billable minutes × the configured rate, rounded to four decimals per job.
- Runner OS is classified from labels: a label containing `macos` or starting with `mac` → macOS; a label containing `windows` → Windows; otherwise Linux. Self-hosted, custom and larger-runner labels fall through to Linux unless they contain those strings.
- Standard rates are GitHub-hosted list prices: Linux `$0.008`, Windows `$0.016`, macOS `$0.08` per minute; configurable in `[rates]`.
- `runs_analyzed` counts all runs returned; `completed_runs` counts `status == "completed"` (including cancelled); `failed_runs` counts completed runs with conclusion in `failure`, `timed_out`, `startup_failure` or `action_required`; `cancelled_runs` counts `cancelled`/`stale`.
- `retry_runs` counts runs with `run_attempt > 1`; `rerun_attempts` is the sum of extra attempts.
- `failure_rate = failed_runs / completed_runs` (0 when none completed). `by_os` buckets estimated billable minutes and USD by Linux/Windows/macOS.

These are **estimates** derived from GitHub API job data and standard list prices, not an invoice. Public repositories may have standard-hosted minutes included at no charge; private repositories, included minutes, self-hosted or larger runners, spending plans, discounts and per-job rounding differences can change the real bill.

## GitHub client and cache

- Only `GET` is implemented. There is no code path that writes to GitHub. The CLI uses `https://api.github.com`.
- The token comes from `--token`, `GITHUB_TOKEN` or `GH_TOKEN` (in that order) and is sent as `Authorization: Bearer ...` only to the API base URL. A read-only token with access to Actions metadata is enough for runtime analysis; static analysis needs no token.
- Successful responses are cached as JSON under `<cache_dir>/<sha256(base_url + path + "?" + sorted_query)[:24]>.json` with a 15-minute TTL (900 s). `--no-cache` disables reads and writes. Cache read failures (corrupt/stale entries) are ignored; cache write failures are ignored. A relative `cache_dir` is resolved from the process working directory, not necessarily the scan root.
- Error responses map to `GitHubError`: 404 suggests checking that the repository exists and is public; 403/429 rate-limit responses (including a `Retry-After` header) report the limit and suggest setting a read-only `GITHUB_TOKEN`, including `Retry-After` seconds when provided; other HTTP errors include the status and path; network failures and non-JSON responses are reported separately.
- `parse_repo` accepts `owner/repo`, `https://github.com/owner/repo`, trailing `.git`, and `git@github.com:owner/repo.git`.

## Security boundaries

- Static mode performs no network I/O.
- Runtime mode is read-only and needs no scopes beyond public-repo read access; a fine-grained token with `Actions: read` and `Metadata: read` is sufficient for private repositories.
- YAML is loaded with `yaml.safe_load`; no object construction from untrusted YAML.
- HTML renderers escape dynamic values (`html.escape`), and reports include no external scripts or assets. Treat reports from untrusted repositories as untrusted input anyway.
- Workflow files, repository names and API strings are data, never executed.
- Tokens are not written to reports, caches or logs. Cache entries hold API response bodies and timestamps.
- Terminal, Markdown and HTML renderers strip ANSI/OSC escape sequences and non-printable control characters from workflow-derived strings before layout and escaping (`sanitize.py`).
- Findings, warnings and errors may quote workflow names, job/step names and command lines; review reports before publishing.

## CLI exit codes

| Code | Meaning |
| ---: | --- |
| 0 | Success (or score at/above threshold). |
| 1 | Score below `--fail-under` / `thresholds.min_score`, or `init` refused to overwrite. |
| 2 | Invalid CLI values, config error, missing/unreadable repository path, report write failure, or runtime analysis failure (unless `--allow-runtime-failure`). |

`--quiet` suppresses progress, runtime warnings, threshold warnings and "Wrote ..." messages on stderr; the report itself still goes to stdout (or `--output`). A runtime API failure still emits the static-only report, but the CLI exits `2` unless `--allow-runtime-failure` is set, in which case the exit status follows the score threshold.

## Testing

Tests use the standard library `unittest`; pytest is only an optional development dependency. CI runs the suite on Python 3.11–3.13 and self-scans this repository (`runnerledger scan . --no-color --quiet`). Tests cover workflow normalization, every rule's positive/negative paths, config validation, GitHub URL parsing/cache/error mapping, runtime aggregation, scoring, renderers (including HTML escaping and control-sequence stripping), and CLI exit codes/output files.

## Status and limitations

- **Static analysis is heuristic.** It reads YAML only; it does not resolve expressions, composite actions, reusable workflows from other repositories, or organization-level rulesets. Some rules intentionally cover limited patterns (see [rules.md](rules.md)); expect misses and occasional false positives.
- **Runtime cost estimates depend on GitHub API job data and configured rates.** They are subject to API availability, rate limits, pagination caps and label-based OS inference, and are not a billing statement. Public job data may be unavailable for private repositories without a suitable token.
- **Ordering caveat.** Findings are deterministically sorted, but warning order from concurrent per-run job fetches can vary between runs.
- **Not implemented yet:** SARIF output, baseline/compare mode, a GitHub App, and automatic fix PRs. See [roadmap.md](roadmap.md).
