# RunnerLedger report — examples/demo-repo

**CI health: 56/100 · Grade D — At risk**

> Static hygiene 56/100. Add runtime data with --runtime for the full score.

Generated `2026-12-21T07:46:32Z` by RunnerLedger v0.1.0.

## Snapshot

| Metric | Value |
| --- | --- |
| Workflows scanned | 2 |
| Static rules evaluated | 12 |
| Findings | 20 |
| Critical findings | 1 |
| Medium findings | 10 |
| Low findings | 9 |

## Score breakdown

| Component | Score | Weight | Detail |
| --- | ---: | ---: | --- |
| Workflow hygiene | 55.5/100 | 100% | 20 static findings; -44.5 points after per-rule caps |

Scoring is a transparent heuristic: static deductions are capped at twice each rule's weight, and runtime health penalizes failure rate, re-runs and concentration. It is a prioritization aid, not a compliance audit.

## Findings (20)

### 🔴 CRITICAL · RL111 — pull_request_target executes or checks out PR-controlled code

- **Location:** `.github/workflows/pr-label.yml` › job `label` › step 0
- **Message:** pull_request_target workflow checks out or executes code from the pull request head.
- **Suggested fix:** Use `pull_request` for PR code, or isolate untrusted work in a separate workflow with read-only permissions and no secrets.
- **Evidence:** `actions/checkout@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl111)

### 🟡 MEDIUM · RL101 — No concurrency group cancels superseded runs

- **Location:** `.github/workflows/ci.yml`
- **Message:** Workflow has no `concurrency` group, so superseded runs are not cancelled.
- **Suggested fix:** Add a top-level `concurrency` group with `cancel-in-progress: true`.
- **Evidence:** `on: pull_request, push`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl101)

### 🟡 MEDIUM · RL101 — No concurrency group cancels superseded runs

- **Location:** `.github/workflows/pr-label.yml`
- **Message:** Workflow has no `concurrency` group, so superseded runs are not cancelled.
- **Suggested fix:** Add a top-level `concurrency` group with `cancel-in-progress: true`.
- **Evidence:** `on: pull_request_target`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl101)

### 🟡 MEDIUM · RL102 — Dependencies are installed without caching

- **Location:** `.github/workflows/ci.yml` › job `build` › step 2
- **Message:** Job 'build' installs python dependencies without a dependency cache.
- **Suggested fix:** Enable `cache:` on the setup action or add `actions/cache` keyed on the lockfile.
- **Evidence:** `python -m pip install -r requirements.txt`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl102)

### 🟡 MEDIUM · RL102 — Dependencies are installed without caching

- **Location:** `.github/workflows/ci.yml` › job `lint` › step 1
- **Message:** Job 'lint' installs python dependencies without a dependency cache.
- **Suggested fix:** Enable `cache:` on the setup action or add `actions/cache` keyed on the lockfile.
- **Evidence:** `pip install ruff && ruff check .`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl102)

### 🟡 MEDIUM · RL104 — Job has no timeout-minutes

- **Location:** `.github/workflows/ci.yml` › job `build`
- **Message:** Job 'build' has no `timeout-minutes`; a stuck step can run for hours.
- **Suggested fix:** Add `timeout-minutes` sized to the job's normal p95 duration plus headroom.
- **Evidence:** `runs-on: ubuntu-latest`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl104)

### 🟡 MEDIUM · RL104 — Job has no timeout-minutes

- **Location:** `.github/workflows/ci.yml` › job `lint`
- **Message:** Job 'lint' has no `timeout-minutes`; a stuck step can run for hours.
- **Suggested fix:** Add `timeout-minutes` sized to the job's normal p95 duration plus headroom.
- **Evidence:** `runs-on: ubuntu-latest`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl104)

### 🟡 MEDIUM · RL104 — Job has no timeout-minutes

- **Location:** `.github/workflows/pr-label.yml` › job `label`
- **Message:** Job 'label' has no `timeout-minutes`; a stuck step can run for hours.
- **Suggested fix:** Add `timeout-minutes` sized to the job's normal p95 duration plus headroom.
- **Evidence:** `runs-on: ubuntu-latest`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl104)

### 🟡 MEDIUM · RL106 — Large build matrix

- **Location:** `.github/workflows/ci.yml` › job `build`
- **Message:** Job 'build' expands to as many as 16 matrix jobs.
- **Suggested fix:** Move the full matrix to a scheduled workflow or trim OS/runtime combinations on pull requests.
- **Evidence:** `estimated matrix size: 16`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl106)

### 🟡 MEDIUM · RL110 — Workflow permissions are not explicit

- **Location:** `.github/workflows/ci.yml` › job `build`
- **Message:** Workflow does not declare explicit `permissions`; the token may have broader access than needed.
- **Suggested fix:** Add top-level `permissions: contents: read` and grant write scopes only to the jobs that need them.
- **Evidence:** `permissions: <unset>`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl110)

### 🟡 MEDIUM · RL110 — Workflow permissions are not explicit

- **Location:** `.github/workflows/pr-label.yml` › job `label`
- **Message:** Workflow does not declare explicit `permissions`; the token may have broader access than needed.
- **Suggested fix:** Add top-level `permissions: contents: read` and grant write scopes only to the jobs that need them.
- **Evidence:** `permissions: <unset>`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl110)

### 🔵 LOW · RL103 — push and pull_request triggers duplicate CI runs

- **Location:** `.github/workflows/ci.yml`
- **Message:** Workflow runs on both `push` and `pull_request`, which often duplicates CI for branch PRs.
- **Suggested fix:** Restrict `push` to the default branch (for example `branches: \[main\]`) or remove one trigger.
- **Evidence:** `on: push, pull_request`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl103)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/ci.yml` › job `build` › step 0
- **Message:** Action 'actions/checkout@v4' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/checkout@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/ci.yml` › job `build` › step 1
- **Message:** Action 'actions/setup-python@v5' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/setup-python@v5`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/ci.yml` › job `build` › step 4
- **Message:** Action 'actions/upload-artifact@v4' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/upload-artifact@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/ci.yml` › job `lint` › step 0
- **Message:** Action 'actions/checkout@v4' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/checkout@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/ci.yml` › job `lint` › step 2
- **Message:** Action 'actions/cache@v4' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/cache@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL105 — Action reference is not pinned to a commit SHA

- **Location:** `.github/workflows/pr-label.yml` › job `label` › step 0
- **Message:** Action 'actions/checkout@v4' uses a mutable ref instead of a full commit SHA.
- **Suggested fix:** Pin to a 40-character commit SHA (Dependabot can keep the pin updated).
- **Evidence:** `actions/checkout@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl105)

### 🔵 LOW · RL108 — Cache key is not tied to a lockfile

- **Location:** `.github/workflows/ci.yml` › job `lint` › step 2
- **Message:** Cache key 'ruff-cache' in job 'lint' is not tied to a lockfile hash.
- **Suggested fix:** Include `hashFiles()` in the key so dependency changes invalidate the cache.
- **Evidence:** `ruff-cache`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl108)

### 🔵 LOW · RL109 — Artifact retention is unbounded

- **Location:** `.github/workflows/ci.yml` › job `build` › step 4
- **Message:** Artifact upload in job 'build' does not set `retention-days`.
- **Suggested fix:** Set `retention-days: 7` (or the shortest period that supports debugging).
- **Evidence:** `actions/upload-artifact@v4`
- **Rule docs:** [view documentation](https://github.com/mxuende/runnerledger/blob/main/docs/rules.md#rl109)

## Runtime

Runtime data was not collected. Run `runnerledger scan . --runtime owner/repo --format markdown` to add billable minutes, cost estimates and failure-rate signals.

## Workflows

| Workflow | Path | Triggers | Jobs | Concurrency | Permissions |
| --- | --- | --- | ---: | --- | --- |
| Demo CI | `.github/workflows/ci.yml` | pull_request, push | 2 | no | default |
| PR labeler | `.github/workflows/pr-label.yml` | pull_request_target | 1 | no | default |

---

*Costs are estimates using GitHub's standard hosted-runner per-minute rates (Linux $0.008, Windows $0.016, macOS $0.08) and per-job minute rounding. Override rates in `.runnerledger.toml`. RunnerLedger only performs read-only GET requests.*

