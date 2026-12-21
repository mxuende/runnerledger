# Verification record — 2026-12-21

This is a local evidence record for the `v0.1.0` source tree. It is **not** public CI, a PyPI release, or adoption evidence. Re-run the commands on the final commit and in public CI before making release claims.

## Environment

- Windows, PowerShell; working directory: repository root.
- Local test interpreter: `.venv\Scripts\python.exe` — Python 3.14.8.
- `PyYAML` 6.0.5 from the bundled `.deps` directory (local tests) or from the clean install below.
- No network was used by the unit tests or the static scans.

## 1. Unit tests

```powershell
$env:PYTHONPATH = "src;.deps"
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Observed: **115 tests ran, OK**, exit code `0` (about 0.56 s). The suite has nine modules: `test_analyze` (11), `test_cli` (13), `test_config` (7), `test_github` (12), `test_renderers` (12), `test_rules` (28), `test_runtime` (13), `test_scoring` (9), `test_workflows` (10).

## 2. Static self-scan

```powershell
$env:PYTHONPATH = "src;.deps"
.\.venv\Scripts\python.exe -m runnerledger scan . --no-color --format json --quiet
```

Observed: exit code `0`; **3 workflows, 0 findings, score 100/100, grade A**, `runtime_available=false`, `runtime_complete=false` (static mode).

## 3. Synthetic demo

```powershell
$env:PYTHONPATH = "src;.deps"
.\.venv\Scripts\python.exe scripts\build_demo.py
```

Observed: **2 intentionally flawed workflows, 20 findings (1 critical, 10 medium, 9 low), score 56/100, grade D**, exit code `0`. The same run regenerated `docs/index.html`, `docs/demo-report.html`, `docs/demo-report.md`, `docs/demo-report.json` and `docs/demo-report.txt`. This is a synthetic fixture, not a customer or savings claim.

## 4. Wheel build and clean install

```powershell
# Build tools were installed into the ignored .tmp/build-tools directory for this local check.
$env:PYTHONPATH = (Join-Path (Get-Location) ".tmp\build-tools")
python -m build --wheel --no-isolation --outdir dist
python -m venv .tmp\venv-install
.\.tmp\venv-install\Scripts\python.exe -m pip install dist\runnerledger-0.1.0-py3-none-any.whl
.\.tmp\venv-install\Scripts\python.exe -m runnerledger version
```

Observed: `dist\runnerledger-0.1.0-py3-none-any.whl` built (52,891 bytes); the wheel installed into the fresh local virtual environment with exit code `0`; `runnerledger version` printed `runnerledger 0.1.0`; scanning `examples/demo-repo` from the installed wheel produced 56/D, 2 workflows and 20 findings. Build tools and the virtual environment are local ignored artifacts, not part of the package.

## 5. Live read-only runtime smoke tests

These were manual, read-only checks against public GitHub Actions data on 2026-12-21. The token was read from the local `gh` login into `GITHUB_TOKEN` for the command, was not printed, and `--no-cache` was used so no API response was persisted. Only aggregate figures are recorded here; no private workflow content was published.

Command shape (PowerShell; `$env:GITHUB_TOKEN` is supplied from your own login):

```powershell
$env:PYTHONPATH = "src;.deps"
.\.venv\Scripts\python.exe -m runnerledger scan examples\demo-repo --no-color --format json --quiet --runtime actions/toolkit --days 30 --max-runs 20 --max-workers 4 --no-cache
```

| Target | Exit | Runtime available / complete | Runs analyzed | Completed / failed runs | Jobs analyzed / failed jobs | Billable minutes (estimate) | USD (estimate) | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `actions/toolkit` | 0 | true / true | 20 | 20 / 8 | 24 / 1 | 61.0 | 1.464 | `RT201` high; no warnings or errors |
| `cli/cli` | 0 | true / false | 20 | 20 / 3 | 18 / 0 | 21.0 | 0.168 | `runtime.partial=true`; one job fetch hit `WinError 10054`; report still emitted, runtime score withheld |

The `actions/toolkit` run shows the normal path: 20 runs, 24 jobs, one failed job, estimated 61.0 billable minutes and USD 1.464, with `runtime_complete=true`. The `cli/cli` run shows the partial-data path: one job fetch failed with a transient network error, the warning was recorded, `runtime_complete=false`, and the report was still produced without inventing missing data. These figures are estimates, not billing statements.

## Not verified in this checkpoint

- Public GitHub CI on Python 3.11–3.13.
- PyPI publication or a tagged public release.
- Real users, stars, downloads, contributors, external issues/PRs or testimonials.
- Behavior on private repositories, larger runners, or non-standard billing arrangements.

Update the launch documents only with results you can reproduce from the final published commit.
