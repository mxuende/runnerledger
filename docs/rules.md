# RunnerLedger rules

This page is the reference for every built-in rule. Static rules live in `src/runnerledger/rules.py`; runtime rules live in `src/runnerledger/runtime.py`. Each finding links to `#rlxxx` or `#rtxxx` on this page. Weights feed the health score described at the bottom.

Static rules inspect workflow YAML only. They are conservative pattern checks, not a complete semantic or security analysis. Runtime rules require `--runtime OWNER/REPO` and successful read-only GitHub API data; their minutes, costs and shares are estimates.

## RL000

**Workflow YAML is invalid** · correctness · weight 10 · high

**Triggers when** `yaml.safe_load` raises an error, the top-level document is not a mapping, or the workflow file cannot be read. Other static rules skip that file so they do not produce misleading findings.

**Why it matters** A workflow that cannot be parsed cannot be analyzed or reliably maintained, and usually indicates a copy/paste or indentation error.

**Fix** Correct the YAML and run `runnerledger scan .` again.

## RL101

**No concurrency group cancels superseded runs** · cost · weight 5 · medium

**Triggers when** a parsed workflow has no top-level `concurrency` and listens to at least one of `push`, `pull_request`, `pull_request_target`, `workflow_dispatch` or `schedule`. Workflows triggered only by `workflow_call` are skipped, as are workflows whose events do not include one of those five triggers.

**Why it matters** Rapid pushes and PR updates can queue redundant runs that consume minutes and delay feedback.

**Fix**

```yaml
concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Use `cancel-in-progress: false` for release/deploy workflows where every run must finish.

## RL102

**Dependencies are installed without caching** · cost · weight 4 · medium

**Triggers when** a step's `run` matches a dependency-install command and the job has neither a matching setup-action cache nor an `actions/cache` step whose `key`, `path` or `restore-keys` mentions that ecosystem. Detection is pattern-based on `run` text: node (`npm ci|install|i`, `yarn`, `pnpm install`), Python (`pip install`, `python -m pip install`, `uv sync|pip install`), Java (`gradlew`, `gradle`, `mvn`), Ruby (`bundle install`) or .NET (`dotnet restore|build|test`). Setup-action cache flags are `cache:` on setup-node/python/java/dotnet and `bundler-cache` on setup-ruby. At most one finding is reported per job, at the first matching step. Comments or wrapper scripts can fool the pattern; this is a heuristic.

**Why it matters** Dependency downloads are often a large avoidable part of a CI run.

**Fix**

```yaml
- uses: actions/setup-python@0b93645e9fea7318ecaed2b359559ac225c90a2b
  with:
    python-version: "3.12"
    cache: pip
    cache-dependency-path: pyproject.toml
```

## RL103

**push and pull_request triggers duplicate CI runs** · cost · weight 2 · low

**Triggers when** both `push` and `pull_request` are present in `on`. Branch filters are not inspected.

**Why it matters** Pushing to a branch that is also a PR head can run the same checks twice. This is sometimes intentional; treat it as a prompt to verify.

**Fix** Restrict `push` to the default branch:

```yaml
on:
  push:
    branches: [main]
  pull_request:
```

or remove one trigger if you do not need both.

## RL104

**Job has no timeout-minutes** · reliability · weight 3 · medium

**Triggers when** a regular job (not a reusable-workflow call with `uses:`) has no integer `timeout-minutes`. Non-integer values are treated as missing.

**Why it matters** A hung job can occupy a runner until the platform default (up to 360 minutes).

**Fix** Set a timeout sized to the job's normal p95 plus headroom, e.g. `timeout-minutes: 20`.

## RL105

**Action reference is not pinned to a commit SHA** · security · weight 1 · low/medium

**Triggers when** a `uses:` value is not local (`./...`) or a Docker reference (`docker://`):

- No `@` is present: **medium**.
- A ref after `@` is a 40-character hex SHA: no finding. The SHA's existence and origin are not verified.
- Otherwise, **low** only if the ref starts with `v` or `V`, is a numeric version such as `4` or `4.2.2`, or is `main`, `master`, `HEAD` or `latest`.

Other non-SHA refs such as `release-1`, `stable` or `develop` are not flagged by this rule. Tags and branches are mutable, so a moved ref changes the code that runs with your token.

**Fix** Pin to a full 40-character commit SHA and let Dependabot update it:

```yaml
- uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
```

## RL106

**Large build matrix** · cost · weight 2 · medium

**Triggers when** the estimated matrix size is greater than 12. The estimate multiplies the lengths of list-valued axes (each axis counted as at least 1), ignores non-list axes, adds the number of `include` entries, and subtracts the number of `exclude` entries (minimum 1). If there is no list-valued axis, the size is 0 and the rule does not fire. `include` and `exclude` entries are counted by length, not matched against combinations, so this is a heuristic.

**Why it matters** Every matrix cell is a separate job; large matrices multiply minutes and failure fan-out.

**Fix** Move the full matrix to a scheduled workflow, trim OS/runtime combinations on pull requests, or use `exclude`.

## RL107

**Job uses a higher-cost runner class** · cost · weight 1 · low/info

**Triggers when** `runs-on` labels mention `macos` (low, 10× the Linux rate) or `windows` (info, 2× the Linux rate). macOS takes precedence if both appear. Labels matching neither, including self-hosted/custom labels, are not flagged.

**Why it matters** Portable checks on expensive runners can silently inflate the bill.

**Fix** Keep platform-specific tests on their platform and run lint/unit tests on `ubuntu-latest`.

## RL108

**Cache key is not tied to a lockfile** · reliability · weight 2 · medium/low

**Triggers when** a step's action path contains `actions/cache` (including `actions/cache/restore` and `actions/cache/save`) and either has no `key` (medium) or its `key` does not contain `hashFiles(` (low). Any `hashFiles(` expression passes; the rule does not verify that it hashes a lockfile or that the path is correct.

**Why it matters** A static key never invalidates; a key without a lockfile hash can restore incompatible dependencies.

**Fix**

```yaml
key: ${{ runner.os }}-deps-${{ hashFiles('**/package-lock.json') }}
restore-keys: |
  ${{ runner.os }}-deps-
```

## RL109

**Artifact retention is unbounded** · cost · weight 0.5 · low/info

**Triggers when** a step's action path contains `actions/upload-artifact` and `retention-days` is omitted (low) or is an integer greater than 14 (info). Non-integer values (including numeric strings) and integers at most 14 are ignored.

**Why it matters** Artifacts count against repository storage until they expire.

**Fix** Use `retention-days: 7` (or 7–14) for test artifacts; publish releases through GitHub Releases instead of long-lived artifacts.

## RL110

**Workflow permissions are not explicit** · security · weight 3 · medium

**Triggers when** a workflow has jobs, has no top-level `permissions`, and at least one job also has no `permissions`. The finding is reported once, at the first such job. If the workflow declares top-level `permissions` (including an empty mapping or `write-all`), or every job declares `permissions`, there is no finding. This rule checks only whether `permissions` is declared, not whether the declared scopes are least-privilege.

**Why it matters** Explicit least-privilege permissions reduce the impact of a compromised action or script.

**Fix** Add top-level `permissions: contents: read` and grant write scopes only to jobs that need them.

## RL111

**pull_request_target executes or checks out PR-controlled code** · security · weight 6 · critical

**Triggers when** the workflow listens to `pull_request_target` and, for any step:

- the step uses an action path containing `actions/checkout` and its `with.ref` contains `pull_request.head`; or
- the combined `uses`, `run` and `with` key/value text matches `github.event.pull_request.head`, `github.head_ref` or `refs/pull/`.

This is text matching, not taint analysis: a reference in a string, comment or benign `refs/pull/` expression can be flagged.

**Why it matters** `pull_request_target` runs with the base repository's token and secrets. Checking out or executing the PR head there can expose them to untrusted code.

**Fix** Use `pull_request` for PR code. If you must use `pull_request_target` for labelling or comments, do not check out the PR head and do not run PR-controlled scripts; isolate untrusted work in a separate workflow with read-only permissions and no secrets.

## RT201

**Workflow failure rate is high** · runtime · weight 4 · medium/high

**Triggers when** at least 10 runs completed in the window and the failure rate is at least 20% (high at 35% or more). `failure_rate = failed_runs / completed_runs`, where completed runs include cancelled runs. Failed runs are completed runs whose conclusion is `failure`, `timed_out`, `startup_failure` or `action_required`; cancelled and stale runs count as completed but not failed.

**Why it matters** Failing runs still consume runner minutes and slow every contributor. The finding message reports estimated failed billable minutes and USD.

**Fix** Triage the top failing workflows, fix flaky steps, or add a cheap pre-flight check before expensive jobs.

## RT202

**Frequent manual re-runs** · runtime · weight 3 · medium

**Triggers when** at least 3 analyzed runs have `run_attempt > 1` and those runs are at least 5% of analyzed runs (`runs_analyzed > 0`). `retry_runs` counts such runs; `rerun_attempts` in the message is the sum of extra attempts. The API data does not distinguish manual from automated re-runs, and a re-run does not always double total spend, but re-running a whole workflow can double spend for the affected runs and delays feedback.

**Fix** Fix flaky dependencies, retry only the failing step, or split slow jobs so a failure does not rerun everything.

## RT203

**One workflow dominates CI spend** · runtime · weight 2 · low/medium

**Triggers when** total estimated billable minutes are at least 60 and the top workflow by estimated billable minutes accounts for at least 40% of them (medium at 60% or more; otherwise low). The workflow name is attached to the finding.

**Why it matters** Cost and scheduling effort concentrate in one workflow; small improvements there have the largest leverage.

**Fix** Add path filters or concurrency cancellation to that workflow first; split its slowest jobs and cache dependencies.

## RT204

**One job dominates billable minutes** · runtime · weight 1 · low

**Triggers when** total estimated billable minutes are greater than zero and the top job (grouped by workflow and job name across runs) accounts for at least 25% of them and uses at least 30 minutes.

**Fix** Inspect its dependency install and test steps; shard tests, cache package managers, or move slow platform-specific jobs to a scheduled workflow.

## RT205

**Workflow p95 duration exceeds 30 minutes** · runtime · weight 2 · medium

**Triggers when** at least 5 runs completed and a workflow with at least one completed run has a p95 duration of at least 1800 seconds (30 minutes). Up to three slowest workflows are reported, ordered by p95 duration. Durations are computed from run `updated_at - run_started_at` (falling back to `created_at`), clamped at zero.

**Fix** Find and split the slowest job, add caching, or reduce the matrix.

## RT206

**Failed jobs consume a large share of billable minutes** · runtime · weight 3 · medium

**Triggers when** total estimated billable minutes are at least 30, failed jobs account for at least 15% of them, and failed jobs used at least 30 billable minutes. Failed jobs use the same failed conclusions as RT201.

**Why it matters** Money and time are spent on jobs that did not succeed.

**Fix** Run fast lint/unit jobs before expensive builds and use `needs` so a cheap failure stops the pipeline early.

## Runtime accounting

Runtime rules operate on the `RuntimeSummary` built from GitHub REST API run and job data for the selected repository and window.

- Runs are listed newest-first within `days` of the scan time and capped by `max_runs` (the client fetches at most 10 pages of 100 runs). Jobs are fetched per run with bounded concurrency; each run's job list is capped at 5 pages of 100 jobs. A failed job fetch becomes a warning, contributes no jobs for that run, and marks the runtime summary `partial`; runtime findings still evaluate the jobs that were collected.
- Only jobs with `status == "completed"` and a conclusion other than `skipped` enter job aggregates. A job's duration is `completed_at - started_at`, clamped at zero.
- Estimated billable minutes per job are `max(1, ceil(duration_seconds / 60))`. Cost is `billable_minutes × rate`, rounded to four decimals per job.
- Runner OS is inferred from labels: containing `macos` or starting with `mac` → macOS; containing `windows` → Windows; otherwise Linux. Self-hosted, custom and larger-runner labels fall through to Linux unless they contain those strings.
- Default rates are standard GitHub-hosted list prices: Linux `$0.008`, Windows `$0.016`, macOS `$0.08` per minute. Configure `[rates]` to use different rates.
- `runs_analyzed` counts all runs returned; `completed_runs` counts completed runs (including cancelled); `retry_runs` counts runs with `run_attempt > 1`; `rerun_attempts` is the sum of extra attempts.
- Percentiles use linear interpolation over completed-run durations (`median` is p50, `p95` is p95). `failure_rate = failed_runs / completed_runs` and is 0 when no runs completed.
- `by_os` buckets estimated billable minutes and USD by Linux, Windows and macOS.

These are **estimates** from API data and configured list prices, not an invoice. Public repositories may have standard-hosted minutes included at no charge; private repositories, included minutes, self-hosted or larger runners, spending plans, discounts and per-job rounding differences can change the real bill. Runtime analysis also depends on what the GitHub API returns for the repository and window and is subject to rate limits and pagination caps.

## Scoring

Static score starts at 100. Each static finding deducts its rule weight, capped at `2 × weight` per rule; runtime (`RT*`) findings are excluded from the static calculation.

```text
static_score = round(max(0, 100 - Σ min(sum(weights for rule), 2 × weight(rule))), 1)
```

When a runtime summary exists with at least one analyzed run (`runs_analyzed > 0`) and no job fetch failed (`partial` is false):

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

The concentration term applies only when there is at least one workflow row and total estimated billable minutes are at least 60. Without complete runtime data—`--runtime` omitted, a skipped runtime fetch, zero analyzed runs, or a partial summary where at least one job list could not be fetched—`runtime_score` is `null` and `overall = round(static_score)`. The overall score is clamped to 0–100.

Grades: A ≥ 90 (Healthy), B ≥ 80 (Solid), C ≥ 65 (Needs attention), D ≥ 50 (At risk), F < 50 (Critical).

## Status and limitations

- **Static rules are heuristics.** They read YAML only and do not resolve expressions, reusable workflows from other repositories, composite actions, organization rulesets, or actual runtime behavior. Specific rules intentionally cover limited patterns: RL105 only verifies that a non-local, non-Docker action ref is a full 40-character hex SHA (it does not resolve or verify the SHA), RL108 only checks for `hashFiles(`, RL110 only checks declaration, and RL111 is text matching with bounded `env` indirection. Expect both misses and occasional false positives.
- **Runtime rules are estimates, not billing.** They depend on read-only GitHub API job data, configured rates, API availability/rate limits, and pagination caps. They are not a substitute for GitHub's billing reports.
- **Not a full security audit.** Use dedicated security scanners and review workflows in addition to RunnerLedger. Planned work is tracked in [roadmap.md](roadmap.md); no SARIF output, GitHub App, or auto-fix PRs exist yet.
