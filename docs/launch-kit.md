# RunnerLedger launch kit

> **Status date:** 2026-12-21. RunnerLedger `v0.1.0` alpha is **publicly available** at https://github.com/mxuende/runnerledger. The repository, release, green CI run, hosted synthetic demo and HTML dashboard screenshot exist. The package is **not published to PyPI**. Channel posts below remain drafts: publish only where community rules allow and never claim adoption that has not happened.

## 1. Concise repository description

Use for GitHub's repository description / About field (short, factual, no adoption claims):

> Local-first CLI for GitHub Actions: audit workflow YAML and optional read-only run history for wasted minutes, fragile jobs and cost-saving fixes. No telemetry.

Shorter variant:

> Maintainer-first ledger for GitHub Actions cost and workflow fragility. Local-first, read-only, early alpha.

Project one-line description (matches `pyproject.toml` intent):

> Maintainer-first ledger for GitHub Actions: find wasted minutes, fragile workflows, and cost-saving fixes.

## 2. Tagline options

- **Primary:** A maintainer-first ledger for GitHub Actions.
- **Problem-led:** Find wasted GitHub Actions minutes, fragile workflows and cost-saving fixes — from local YAML to optional read-only run history.
- **Design-led:** Local-first GitHub Actions cost and health audit. Read-only by design. No telemetry.
- **Short social:** Your GitHub Actions ledger — local, read-only, transparent.

Use the primary tagline consistently in the README, social preview and launch posts. Do not describe the project as "production-ready", "widely used" or "critical infrastructure".

## 3. README hero copy

Copy below the title in `README.md` (keep the real installation, CLI, rules and license sections after it). Relative links are intentional because this copy lives inside the repository.

```markdown
# RunnerLedger

**A maintainer-first ledger for GitHub Actions.** Find wasted runner minutes, fragile workflows, and cost-saving fixes — from the YAML in your repo to the optional real-run view on GitHub.

RunnerLedger is a small, local-first Python CLI for open-source maintainers. It audits `.github/workflows/*.yml` against 12 conservative static rules and can optionally read recent workflow runs and jobs from the GitHub API (GET-only) to estimate billable minutes and surface 6 runtime findings. Terminal, Markdown, JSON and self-contained HTML reports roll up into a transparent 0–100 heuristic score.

> **Status: v0.1.0 alpha.** Early software seeking real maintainer feedback. Runtime figures are estimates, not a billing statement. The demo is generated from a synthetic, intentionally flawed fixture — not a real customer or a savings case study.

No SaaS account. No telemetry. No workflow writes. No token required for static analysis.

- **Static + optional runtime:** 12 documented static rules (`RL000`, `RL101`–`RL111`) plus optional read-only runtime findings (`RT201`–`RT206`).
- **Transparent scoring:** every deduction maps to a rule and a suggested fix; the formula is published in [`docs/rules.md`](docs/rules.md).
- **Small and inspectable:** Python 3.11+, one runtime dependency (`PyYAML`), standard-library HTTP/TOML, local JSON cache.
- **CI-friendly:** terminal, Markdown, JSON (schema 1.0) and self-contained HTML output, `--fail-under`, and a composite GitHub Action.

[Quick start](#quick-start) · [Synthetic demo](docs/demo-report.md) · [Rules](docs/rules.md) · [Roadmap](docs/roadmap.md)
```

**Badges:** the README currently shows CI (live workflow badge), Python, MIT, no telemetry and alpha. There is **no PyPI badge** because the package is not published to PyPI; install from source. Do not add a PyPI badge or `pip install runnerledger` instructions until a real package page exists.

**Hero image:** `assets/dashboard.png` is a real capture of the generated HTML report for the synthetic demo. Markdown used in the README:

```markdown
![RunnerLedger HTML dashboard for the synthetic demo repository: 56/100, grade D, 20 findings](assets/dashboard.png)
```

Caption: *Screenshot of the generated HTML report for the synthetic `examples/demo-repo` fixture (static mode): 2 intentionally flawed workflows, 20 findings, 56/100 grade D. Demo data, not a real customer or savings claim.*

## 4. Demo screenshot guidance

**Current state:** `assets/dashboard.png` exists and is a real 1440×1050 capture of the generated `docs/index.html` in headless Edge. It is labeled synthetic everywhere it appears. No terminal screenshot or GIF has been produced yet; those remain optional. Do not publish a hand-drawn mockup as if it were actual output.

### What to capture

1. **Terminal report (primary image).** From the repo root, run the tool against the synthetic demo:
   ```bash
   runnerledger scan examples/demo-repo --no-color
   ```
   Capture a fixed-width terminal (about 100 columns is readable) showing the header, **56/100 · Grade D**, the **20 findings** count and a few representative findings, including the critical `RL111` finding. If the command prints a local absolute path, redact your username/local path; do not alter any score or finding text.
2. **HTML dashboard (secondary image).** Generate the self-contained report and open it in a browser:
   ```bash
   runnerledger scan examples/demo-repo --format html -o report.html
   ```
   Capture the dashboard header/score and findings list. Use the real generated HTML (or the already-generated [`docs/index.html`](index.html) / [`docs/demo-report.html`](demo-report.html) as the source), not a redesign with invented data.
3. **Optional GIF/video (only if genuine).** A short screen recording of the commands above is fine; do not simulate loading states or fake before/after numbers.

### Where to save and how to label

- Actual path: `assets/dashboard.png` (HTML dashboard capture, committed). Optional future paths: `assets/demo-terminal.png` for a terminal capture.
- README image line currently in use:
  ```markdown
  ![RunnerLedger HTML dashboard for the synthetic demo repository: 56/100, grade D, 20 findings](assets/dashboard.png)
  ```
- Caption to place beside/below the image: **"Synthetic demo fixture: 2 intentionally flawed workflows, 20 findings, 56/100 (static mode). Not a real customer or savings claim."**
- If hosting externally instead, use `https://github.com/mxuende/runnerledger/blob/main/assets/dashboard.png` once committed and pushed (verify it resolves).
- Redact tokens, private repository names, local user paths and private workflow content. Check readability at GitHub's scaled display width and provide descriptive alt text.

## 5. Social preview copy

GitHub repository social preview (use GitHub's current recommended image dimensions; check the preview in repository settings after upload):

- **Headline:** `RunnerLedger`
- **Subhead:** `A maintainer-first ledger for GitHub Actions`
- **Supporting line:** `Find wasted minutes and fragile workflows. Local-first. Read-only. No telemetry.`
- **Footer:** `v0.1.0 alpha · Python 3.11+ · MIT`
- **Alt text:** `RunnerLedger social preview: a maintainer-first ledger for GitHub Actions. Local-first, read-only, no telemetry. v0.1.0 alpha.`

Metadata copy:

- **Title:** `RunnerLedger — a maintainer-first ledger for GitHub Actions`
- **Meta description:** `Audit GitHub Actions workflow YAML and optional read-only run history for wasted minutes, fragile jobs and cost-saving fixes. Local-first, no telemetry. v0.1.0 alpha.`
- **Open Graph title:** `RunnerLedger — GitHub Actions cost and health audit`
- **Open Graph description:** `Static YAML rules + optional read-only runtime estimates, a transparent score, and plain-file reports. No SaaS account or telemetry.`

Optional short social post (publish only after release):

> RunnerLedger v0.1.0 alpha is out: a local-first, read-only CLI that audits GitHub Actions YAML and optional run history for wasted minutes, fragile workflows and cost-saving fixes. 12 static + 6 runtime rules, a transparent score, no telemetry, one runtime dependency. The demo is a synthetic fixture, not a customer case. Feedback welcome: https://github.com/mxuende/runnerledger

## 6. GitHub topics

Add these lowercase, hyphenated topics to the repository (only keep ones that accurately describe it):

```text
github-actions
github-actions-workflows
ci
ci-cd
devops
python
cli
static-analysis
cost-optimization
maintainer-tools
developer-tools
```

## 7. Release notes for v0.1.0

> **Release copy.** `v0.1.0` was tagged on 2026-12-21 and the live GitHub release uses generated notes from the commit history; this is the human-readable long-form version kept for launch posts and future release pages. If the public tag date differs from 2026-12-21 recorded in `CHANGELOG.md`, update the changelog and release date together.

````markdown
# RunnerLedger v0.1.0 — initial alpha

**Release date:** 2026-12-21

RunnerLedger is a local-first, read-only CLI for maintainers who want to find wasted GitHub Actions minutes, fragile workflows and practical fixes without adding a SaaS account.

## Highlights

- **Static workflow audit:** 12 conservative rules (`RL000`, `RL101`–`RL111`) covering correctness, cost, reliability and security hygiene, with workflow/job/step locations, evidence and fix suggestions.
- **Optional runtime analysis:** `--runtime owner/repo` uses read-only GitHub API GET requests to estimate billable minutes and flag failure-rate, retry, concentrated-cost and slow-workflow patterns (`RT201`–`RT206`).
- **Transparent score:** 0–100 heuristic with published per-rule caps and grades; no black-box scoring.
- **Four report formats:** terminal, Markdown, JSON (schema 1.0) and self-contained HTML.
- **Maintainer workflow:** TOML config (`runnerledger init`), rule/workflow ignores, configurable rates, `--fail-under`, and a composite GitHub Action.
- **Small footprint:** Python 3.11+, one runtime dependency (`PyYAML`), standard-library HTTP/TOML, `unittest` tests. No telemetry and no repository writes.

## Quick start

```bash
git clone https://github.com/mxuende/runnerledger
cd runnerledger
python -m pip install -e .
runnerledger scan . --no-color
runnerledger scan examples/demo-repo --no-color
runnerledger scan examples/demo-repo --format html -o report.html
```

PyPI is **not** published; use the source install above. Hosted demo: https://mxuende.github.io/runnerledger/.

## Verification

Local checkpoint on 2026-12-21 (not a substitute for public CI):

- 115 tests passed on Python 3.14.8 with bundled PyYAML 6.0.5, including dedicated CLI, analyze and renderer tests.
- Self-scan: 3 workflows, 0 findings, 100/100 grade A (static only).
- Synthetic demo: 2 intentionally flawed workflows, 20 findings (1 critical, 10 medium, 9 low), 56/100 grade D (static only). This is a fixture, not a real customer or savings case study.

Public CI: https://github.com/mxuende/runnerledger/actions/runs/50777392011 — green on Python 3.11, 3.12 and 3.13 plus the demo-report job.

## Known limitations

- Early alpha (`v0.1.0`); not production-ready or a compliance/security audit.
- Static analysis reads YAML only and does not resolve arbitrary GitHub expressions, remote reusable workflows, composite actions or organization-level rulesets.
- Runtime figures are estimates from public API data and standard list prices with per-job rounding; private repos, included minutes, larger runners, discounts and billing differences can change the real bill. Not a billing statement.
- No SARIF output, GitHub App, automatic fix PRs or hosted SaaS dashboard yet.
- Public CI on Python 3.11–3.13 is green for `v0.1.0`; this does not validate every environment or edge case. Read-only runtime smoke results on public repositories are recorded in [`docs/verification.md`](verification.md); they are estimates, not a billing statement.

## Feedback and security

- Issues: https://github.com/mxuende/runnerledger/issues
- Discussions: https://github.com/mxuende/runnerledger/discussions
- Security reports: follow `SECURITY.md` (do not open a public issue for vulnerabilities).
- Full changelog: https://github.com/mxuende/runnerledger/releases/tag/v0.1.0 / `CHANGELOG.md`.

RunnerLedger is MIT licensed. Thanks for trying an early release — feedback on false positives, rule thresholds and runtime estimation assumptions is especially useful.
````

## 8. Short demo script (60–90 seconds)

**Setup before recording:** from a clean checkout, install with `python -m pip install -e .` (or use `PYTHONPATH=src python -m runnerledger ...` in bash). Use a terminal with readable font size. The demo uses only the synthetic fixture, so no token or network is needed.

| Time | On screen | Narration / action |
| --- | --- | --- |
| 0–10s | Repo or terminal with `examples/demo-repo` visible | "This is RunnerLedger, a local-first, read-only audit for GitHub Actions. I am using the synthetic demo repo shipped with the project; it is intentionally flawed, so these are real tool findings from a fixture, not a customer." |
| 10–20s | Run `runnerledger scan examples/demo-repo --no-color` | "Static mode needs no token and makes no network calls. It reads the workflow YAML and returns a 56 out of 100, grade D, with 20 findings across two workflows." |
| 20–35s | Scroll the terminal findings | "Each finding names the rule, workflow/job/step, evidence and a suggested fix. Here is the critical RL111: a `pull_request_target` workflow checking out PR-controlled code. There are also missing concurrency, caching and timeout hygiene findings, a large matrix and mutable action refs." |
| 35–45s | Run `runnerledger rules --category cost` | "The rule catalog is built in, so you can inspect the checks and thresholds instead of treating the score as a black box." |
| 45–60s | Run `runnerledger scan examples/demo-repo --format html -o report.html`, then open `report.html` | "Reports are available as terminal, Markdown, JSON or a self-contained HTML dashboard. This is the actual HTML report for the synthetic demo." |
| 60–75s | Show README or repository page | "Runtime mode is optional: it uses read-only GitHub API GET requests to estimate billable minutes and flag failure, retry and concentration patterns. It is an estimate, not a billing statement. RunnerLedger is v0.1.0 alpha, MIT, Python 3.11+, one runtime dependency, no telemetry." |
| 75–85s | Show `https://github.com/mxuende/runnerledger` and `https://mxuende.github.io/runnerledger/` on screen | "Try it on a repo you maintain and tell us where rules are noisy or missed. Repo and synthetic demo are linked below. Feedback and minimal workflow reproductions are very welcome." |

**Copy-paste commands shown in the demo:**

```bash
# after: python -m pip install -e .
runnerledger scan examples/demo-repo --no-color
runnerledger rules --category cost
runnerledger scan examples/demo-repo --format html -o report.html
# open report.html in a browser

# Optional runtime view on a repository you maintain (read-only GETs):
# runnerledger scan . --runtime OWNER/REPO --format markdown -o ci-report.md
```

**If not installed (bash):**

```bash
PYTHONPATH=src python -m runnerledger scan examples/demo-repo --no-color
```

Do not record the optional runtime command unless you have first run it successfully on a repository you control and redacted any private details.

## 9. Link and asset status

| Asset / link | Current status | Where used |
| --- | --- | --- |
| `https://github.com/mxuende/runnerledger` | Live public repository | README, release notes, launch posts |
| `https://mxuende.github.io/runnerledger/` | Live GitHub Pages synthetic demo | README, release notes, posts |
| `https://github.com/mxuende/runnerledger/releases/tag/v0.1.0` | Public `v0.1.0` release created 2026-12-21 | Release notes, application evidence |
| `https://github.com/mxuende/runnerledger/actions/runs/50777392011` | Green default-branch CI run (Python 3.11–3.13 + demo-report) | Release notes, application evidence |
| PyPI | **Not published.** No PyPI badge or PyPI install instructions. | README badges/install docs |
| `assets/dashboard.png` | Real HTML dashboard screenshot of the synthetic demo, committed | README hero |
| `https://github.com/mxuende/runnerledger/discussions` | Live Discussions enabled; no external threads yet | Release notes, feedback links |
| `https://github.com/mxuende` | Public maintainer profile | Codex OSS application |
| `2026-12-21` | Public release date | Release notes, CHANGELOG |
