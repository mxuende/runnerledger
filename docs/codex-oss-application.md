# OpenAI Codex for OSS — application preparation pack

> **Internal working document, not an official application form or a promise of selection.** Program details can change. Re-check the [official Codex for Open Source page](https://openai.com/form/codex-for-oss/) and the program terms linked from it immediately before submitting.
>
> **Status date:** 2026-12-21. RunnerLedger is currently **local-only and has not been publicly released**. This pack describes verified local evidence, drafts answers in advance, and leaves publication URLs as explicit placeholders. Do not submit until the repository is public and every claim below is true at submission time.

## 1. Goal and honest position

The goal is to submit a credible application for **OpenAI Codex for Open Source**, whose published benefit for selected maintainers is **6 months of ChatGPT Pro, which includes Codex** (plus, as described on the official page, conditional access to Codex Security and API credits). Selection is discretionary and is not guaranteed.

RunnerLedger is a new, small, maintainer-focused developer tool. It is **not yet a widely used or critical open-source project**, and there are no verified external users, stars, downloads, testimonials or production deployments to cite. The right strategy is to earn real usage and maintenance evidence first, then apply with a truthful record. Until then, do not describe RunnerLedger as "widely adopted", "production-ready", "enterprise-grade" or "critical infrastructure".

What RunnerLedger can honestly offer today:

- A working local alpha (`v0.1.0` in source) that turns GitHub Actions workflow YAML into explained, severity-ranked findings and a transparent 0–100 heuristic score.
- An optional read-only runtime mode that estimates billable minutes and highlights failure, retry, concentration and slow-workflow signals from recent GitHub Actions runs and jobs.
- A deliberately small, local-first design: Python 3.11+, one runtime dependency (`PyYAML`), no SaaS account, no telemetry and no repository writes.
- A concrete, narrowly scoped plan for how Codex/ChatGPT would be used to improve triage, test coverage, documentation and release hygiene.

## 2. Official program snapshot — accessed 2026-12-21

Source: [Codex for Open Source | OpenAI](https://openai.com/form/codex-for-oss/) (the page links to a developer page at `https://developers.openai.com/codex/codex-for-oss`). The following is a paraphrase of what the official page stated on the access date, not legal or eligibility advice.

| Topic | What the official page says (2026-12-21) | What is not stated / unknown |
| --- | --- | --- |
| Purpose | Supports maintainers behind critical open-source software; aims to reduce coding and review load for real maintenance workflows. | No single definition of "critical" or formula for assessing it is published. |
| Who can apply | Maintainers of active open-source projects; a developer can apply for their own project or nominate another maintainer. | No numeric minimum for stars, users, downloads, revenue or project age is stated. Absence of a stated threshold is not a guarantee. |
| What reviewers look for | Meaningful usage, broad adoption, or clear importance to the software ecosystem; signals include repository usage, ecosystem importance and evidence of active maintenance such as PR review, issue triage and release management. | Relative weighting, scoring rubric, acceptance rate and competitive strength of a new project are not published. |
| Benefits for selected maintainers | 6 months of ChatGPT Pro, which includes Codex; conditional access to Codex Security; API credits for coding, maintainer automation, release workflows and core OSS work. | Credit amounts, approval conditions and duration of any additional benefits are not stated in the page text reviewed. Do not assume API credits or Codex Security access are guaranteed. |
| Process | Applications are reviewed on a rolling basis; selected applicants are notified by email. The form asks for name, email, public profile URL, public repository URL and primary/core maintainer role. | Review turnaround, decision criteria and notification timing beyond "rolling" are not published. |
| Terms | The form links to Codex for Open Source Program Terms. | Read the linked terms on submission day; do not rely on this internal note as a substitute. |

**Unknowns to keep explicitly marked in our own planning:** exact eligibility thresholds, geographic or account restrictions not shown in the page text reviewed, expected review time, whether a brand-new project with no external adoption is competitive, and any obligation or reporting requirement attached to benefits. If the official page changes, the page and terms win over this document.

## 3. Current verified checkpoint (local only)

These facts were checked in the local workspace on 2026-12-21. They are **local evidence**, not public adoption metrics.

| Check | Observed result | Evidence / command | Status |
| --- | --- | --- | --- |
| Tests | **115 tests passed** on Python 3.14.8 with bundled PyYAML 6.0.5, including dedicated CLI, analyze and renderer modules | `PYTHONPATH=src;.deps .venv\Scripts\python.exe -m unittest discover -s tests -q` | Verified locally |
| Self-scan | **3 workflows, 0 findings, 100/100, grade A "Healthy"**, static only | `runnerledger scan . --no-color --format json` | Verified locally |
| Synthetic demo | **2 intentionally flawed demo workflows, 20 findings** (1 critical, 10 medium, 9 low), **56/100, grade D "At risk"**, static only | `runnerledger scan examples/demo-repo --no-color --format json`; report in [`docs/demo-report.md`](demo-report.md) | Verified locally; synthetic fixture, not a customer |
| Rule catalog | 12 static rules (`RL000`, `RL101`–`RL111`) and 6 runtime rules (`RT201`–`RT206`) | [`docs/rules.md`](rules.md), [`src/runnerledger/rules.py`](../src/runnerledger/rules.py), [`src/runnerledger/runtime.py`](../src/runnerledger/runtime.py) | In source |
| Runtime live mode | Unit tests exercise runtime aggregation and GitHub client behavior; a real GitHub API run was **not** part of this checkpoint | [`tests/test_runtime.py`](../tests/test_runtime.py), [`tests/test_github.py`](../tests/test_github.py) | Live end-to-end validation still required |
| License | MIT, copyright 2026 mxuende | [`LICENSE`](../LICENSE) | In repo |
| Public release | **None verified**: no public repo URL, no tag/release, no CI run URL, no PyPI listing, no hosted demo URL | Local folder only; README/PyPI/GitHub Pages links are forward-looking until publication | **Not ready to submit** |

The demo is a deliberately imperfect fixture used to exercise every report format. Its score and findings are real output from the fixture, **not** evidence of real-world savings, adoption or a production audit.

## 4. Eligibility and positioning assessment

### 4.1 Strengths we can defend

1. **Clear maintainer problem.** GitHub Actions users can inspect YAML hygiene, API run history and a bill separately; RunnerLedger puts static workflow findings and optional runtime cost/failure signals into one local report with concrete fix suggestions.
2. **Transparent, conservative analysis.** Every deduction maps to a documented rule and a severity; per-rule caps prevent repeated findings from overwhelming the score. The scoring formula and thresholds are published in [`docs/rules.md`](rules.md).
3. **Small, inspectable implementation.** One runtime dependency, Python standard library for HTTP and TOML, `unittest` tests, no SaaS, no telemetry and no writes to GitHub. Static mode only reads YAML; runtime mode is GET-only.
4. **Maintainer-friendly output.** Terminal, Markdown, JSON (schema 1.0) and self-contained HTML reports; a composite GitHub Action; a config file and `--fail-under` threshold.
5. **A real maintenance plan we can execute without a large team.** Rule fixtures, issue triage, docs and small releases are well suited to a focused maintainer workflow.

### 4.2 Gaps against the official signals — be candid

- **No public repository yet.** The application form requires a public repository URL and public profile URL; both are placeholders today.
- **No external usage or adoption evidence.** We cannot cite stars, downloads, users, testimonials, third-party mentions or "critical" importance. The 100/A self-scan is a self-check, not adoption.
- **No public maintenance history yet.** No public issues, PR reviews, tagged releases or CI runs exist to demonstrate active maintenance. CI workflows are written, but not yet observed green on GitHub.
- **Runtime mode has a local smoke-test record, but no public CI or broad field validation yet.** Local tests and read-only public-repository smoke tests are recorded in [`docs/verification.md`](verification.md); runtime figures are estimates from the public API, not a billing statement.
- **Early alpha and known scope limits.** Static rules do not resolve arbitrary GitHub expressions, external reusable workflows or composite actions; runtime figures are estimates, not a bill; no SARIF, GitHub App or automatic fix PRs yet.
- **Single maintainer, new project.** That is acceptable for an early open-source tool, but it is not the same as a broadly adopted critical project. Do not overstate the maintainer history.

### 4.3 Positioning statement

> RunnerLedger is a small, local-first ledger for maintainers who want to find wasted GitHub Actions minutes, fragile workflows and practical fixes without adding a SaaS dependency. It complements YAML linters and full security scanners by combining conservative static rules with optional, read-only GitHub Actions runtime estimates in one transparent score. It is an early alpha seeking real maintainer feedback, not a finished platform or a replacement for billing data.

The application should be framed as **early-stage, useful, and worth supporting to grow** — not as an already-critical project. The official page invites projects that do not neatly fit to apply and explain their ecosystem role; that is different from inventing adoption. Build public evidence first, then decide when to submit.

## 5. Repository readiness checklist

### 5.1 Already present locally

- [x] MIT license in [`LICENSE`](../LICENSE), matching `pyproject.toml` and README.
- [x] README covers purpose, quick start, CLI, rules, scoring, configuration, GitHub Action, JSON schema, design principles and status ([`README.md`](../README.md)).
- [x] Architecture and known limitations documented in [`docs/architecture.md`](architecture.md).
- [x] Rule catalog and scoring formula documented in [`docs/rules.md`](rules.md); roadmap in [`docs/roadmap.md`](roadmap.md).
- [x] Contribution guide, code of conduct, security policy, bug/feature issue templates and pull-request template exist under [`CONTRIBUTING.md`](../CONTRIBUTING.md), [`CODE_OF_CONDUCT.md`](../CODE_OF_CONDUCT.md), [`SECURITY.md`](../SECURITY.md) and [`.github/`](../.github).
- [x] Package metadata declares Python >=3.11, one runtime dependency (`PyYAML>=6.0`), MIT and console script `runnerledger` ([`pyproject.toml`](../pyproject.toml)).
- [x] Composite Action defined in [`action.yml`](../action.yml).
- [x] CI workflow defines Python 3.11, 3.12 and 3.13 test jobs plus a demo-report job ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)); PR workflow runs tests and self-scan.
- [x] Local test checkpoint: **115 tests pass** on Python 3.14.8; test methods live in nine modules: `test_analyze`, `test_cli`, `test_config`, `test_github`, `test_renderers`, `test_rules`, `test_runtime`, `test_scoring`, `test_workflows`. The suite includes CLI exit-code/output tests, analyze integration tests and renderer escaping tests.
- [x] Local self-scan and synthetic demo outputs verified; static reports and JSON are present under [`docs/`](.).
- [x] Draft launch kit and channel-specific copy exist in [`docs/launch-kit.md`](launch-kit.md) and [`docs/launch-plan.md`](launch-plan.md).

### 5.2 Must complete before applying

- [ ] Publish the repository publicly and set a truthful GitHub description, topics, homepage and public maintainer profile. Use `[REPO_URL]` / `[PUBLIC_PROFILE_URL]` only as temporary placeholders internally.
- [ ] Verify every README and `pyproject.toml` URL, badge and install command resolves. Either publish `v0.1.0` to PyPI or remove/replace the PyPI badge and PyPI-only instructions until it exists. Confirm GitHub Pages demo URL before linking it.
- [ ] Tag and publish a real `v0.1.0` release with notes grounded in [`CHANGELOG.md`](../CHANGELOG.md); record the actual `[RELEASE_URL]`.
- [ ] Observe green CI on the default branch across Python 3.11–3.13; record `[CI_URL]`. Local tests on Python 3.14.8 do not substitute for those CI runs.
- [ ] Run a live read-only `--runtime` smoke test on a repository you control; record only sanitized, reproducible results. Do not publish tokens or private workflow contents.
- [ ] Enable Issues, Discussions and private vulnerability reporting; confirm the contact method in [`CODE_OF_CONDUCT.md`](../CODE_OF_CONDUCT.md) is real and reachable.
- [ ] Add only real `good first issue` items (if any) and verify the issue/PR templates render.
- [ ] Host the generated demo and clearly label it **synthetic**. Add a real terminal/dashboard screenshot produced from the actual tool; see [`docs/launch-kit.md`](launch-kit.md). Do not imply the demo is a real customer or a savings case study.
- [ ] Prepare an independent-maintainer feedback loop: ask a few maintainers (with permission) to run it on repositories they own, then record only real, attributable feedback. Never pressure or pay for positive feedback.
- [x] CLI, analyze, renderer and rule tests are present locally (`test_cli`, `test_analyze`, `test_renderers`, `test_rules`); keep coverage claims tied to these tests rather than claiming exhaustive coverage.
- [ ] Re-read the official program page and terms on submission day; update the date and any changed details in this pack.
- [ ] Replace every `[PLACEHOLDER]` in the final answers with a live URL or a true statement. A placeholder in a submitted application is a failed readiness check.

## 6. Draft answers to application prompts

> These are drafts, not a transcription of an official form. The official form fields visible on 2026-12-21 include first name, last name, email, public profile URL, public repository URL and role (primary or core maintainer). Adapt the narrative answers to the fields actually shown when you apply. Keep first-person, factual and specific. Remove anything not true at submission time.

### 6.1 Identity and role

- **Public profile URL:** `[PUBLIC_PROFILE_URL]`
- **Public repository URL:** `[REPO_URL]`
- **Role:** Primary maintainer (select only if accurate). RunnerLedger is currently authored and maintained by mxuende. There are no external co-maintainers or contributors to claim.
- **Email:** use the email associated with the ChatGPT account.

### 6.2 Project purpose (short)

RunnerLedger is a local-first, read-only CLI that helps open-source maintainers find wasted GitHub Actions minutes, fragile workflows and practical cost or reliability fixes. It scans workflow YAML against 12 conservative static rules, optionally adds read-only runtime estimates from recent GitHub Actions runs and jobs, and reports a transparent 0–100 health score with terminal, Markdown, JSON and self-contained HTML output.

### 6.3 Project purpose (longer draft)

GitHub Actions cost and fragility are easy to miss. A large matrix, missing cache or missing timeout can multiply minutes quietly; a retry or slow workflow can look normal in a list of green checks. Existing workflow linters are useful, but YAML hygiene and observed run behavior are often reviewed in different places, especially for small maintainers who do not want another hosted dashboard or telemetry.

RunnerLedger connects those views in one small Python CLI. Static mode reads `.github/workflows/*.yml` and reports explained findings with a workflow/job/step location, severity, evidence and suggested fix. Optional runtime mode makes GET-only GitHub API requests, aggregates billable-minute estimates using per-job rounding and configurable rates, and flags failure-rate, retry, concentration and slow-workflow patterns. The score is intentionally simple and published, so a maintainer can see why a point was deducted and decide whether the fix is worth it.

The project is early (`v0.1.0` alpha). Its purpose is to give a maintainer a useful, inspectable starting point — not to replace GitHub's billing statement, full security scanners or a human review.

### 6.4 Maintainer role and what I actually do

I am the primary maintainer and author of RunnerLedger. I designed the rule catalog and scoring model, implemented the CLI and GitHub REST client, wrote the static and runtime rules, renderers, tests and documentation, and prepared the CI, release, security and contribution materials. My ongoing responsibilities are to triage reports, turn reproducible false positives into rule fixtures and tests, review and merge changes carefully, keep the documented thresholds honest, manage small releases and answer security reports through the process in [`SECURITY.md`](../SECURITY.md).

RunnerLedger is new; I am not claiming a long public maintenance history or a team of contributors that does not exist. Before applying I will have public commits, a tagged release, green CI, issue/PR activity and real maintainer feedback to substantiate this section. I will also describe any other open-source maintenance I actually do on `[PUBLIC_PROFILE_URL]`.

### 6.5 Why it matters

Small maintainers often pay for CI with time, limited minutes or real money, but they rarely have a dedicated platform team to interpret workflow YAML and run history together. A local tool with no account, no telemetry and one runtime dependency lowers the barrier to a first useful audit. It can surface concrete, explainable starting points — add a concurrency group, bound a job timeout, pin an action, reduce a matrix or investigate expensive failed jobs — while keeping the maintainer in control of what to change. The same report formats can be used locally, in a PR comment artifact or as a simple `--fail-under` gate.

If it earns users, RunnerLedger can become a practical on-ramp for maintainers who want better CI economics before they adopt heavier platforms. That is a goal to earn, not a claim about current adoption.

### 6.6 Why Codex / ChatGPT, and how I would use 6 months of Pro

RunnerLedger's maintenance work is well matched to an agent that can inspect a repository, write focused tests and explain changes: reading issue reports, reproducing a false positive from a minimal workflow, proposing a small rule fix with regression tests, drafting release notes and checking documentation against behavior. I would use Codex as a **maintainer assistant**, not as an unreviewed committer. Every change would be read, tested and approved by me; I would not send secrets, private repository contents or personal data in prompts, and I would keep security-sensitive review manual.

A practical plan if selected:

- **Months 1–2: release and feedback hygiene.** Establish a reliable triage loop, turn reproducible reports into minimal fixtures and regression tests, fix documentation/CLI mismatches, and keep CI green across the supported Python versions. Use Codex for test scaffolding, issue summarization and review checklists; I review every diff.
- **Months 3–4: runtime confidence and rule quality.** Validate runtime estimates against repositories I control, expand negative tests for conservative rules, document known gaps and improve false-positive handling. Use Codex to propose test matrices and small refactors, measured against the existing 115-test baseline and new tests.
- **Months 5–6: contributor onboarding and sustainable cadence.** Improve contributor docs and rule-authoring guidance, prepare a small `v0.2` release only for issues that real users actually report, and write honest before/after notes from my own repositories. If API credits are part of the selected offer, use them only for maintainer automation, test/review workflows and release work that directly benefits the project; do not assume credits or Codex Security access are guaranteed.

Success for this plan would be measured by real maintenance outcomes: reproducible issues resolved, regressions caught by new tests, release reliability, and maintainers finding at least one useful fix — not by purchased or synthetic engagement.

### 6.7 Technical highlights

- **Dual lens, one ledger.** 12 static rules (`RL000`, `RL101`–`RL111`) cover correctness, cost, reliability and security hygiene; optional runtime mode adds 6 findings (`RT201`–`RT206`) from real run/job data.
- **Transparent scoring.** Static score starts at 100 and deducts each rule's weight per finding, capped at `2 × weight` per rule. With runtime data, overall = `round(static × 0.6 + runtime × 0.4)`; grades and thresholds are documented.
- **Conservative by design.** Rules skip workflows they cannot reason about and prefer a missed optimization over a false alarm; findings include the rule, location, evidence and suggested fix.
- **Read-only boundary.** Static mode reads local YAML only. Runtime mode uses `urllib.request` with GET requests, optional token only in the Authorization header, local JSON caching and no repository writes. Tokens are not written to reports or caches.
- **Small dependency surface.** Python 3.11+, one runtime dependency (`PyYAML`), standard-library TOML/HTTP, `unittest` suite. Terminal, Markdown, JSON (schema 1.0) and self-contained HTML reports; composite Action included.
- **Evidence available today.** 115 local tests pass (including dedicated CLI, analyze and renderer tests); self-scan is 100/A on 3 workflows with 0 findings; the synthetic demo is 56/D with 20 findings across 2 intentionally flawed workflows. These are local checks, not adoption metrics.

### 6.8 Novelty and relationship to existing tools

RunnerLedger does not claim to be the only or first GitHub Actions tool. Linters such as actionlint focus on workflow correctness; security scanners such as CodeQL or zizmor cover different security depth; GitHub's own billing and insights views show platform data. RunnerLedger's contribution is the combination: conservative YAML rules plus optional read-only run-history estimates, a published heuristic score and plain-file reports in a small local CLI that does not write to repositories. It is intended to complement those tools, not replace them.

### 6.9 Who uses it? Adoption evidence

**Current truthful answer:** RunnerLedger is not publicly released as of 2026-12-21, so I cannot report external users, stars, downloads, contributors, testimonials or production usage. The current evidence is local: 115 passing tests (including dedicated CLI, analyze and renderer tests), a clean self-scan, and a synthetic demo report. After launch I will report only real, verifiable signals such as public issues, merged external PRs, releases and voluntary feedback, and I will not purchase or fabricate engagement.

If asked for usage numbers before any exist, say "none verified yet" rather than estimating. A blank or zero is more credible than invented adoption.

### 6.10 Maintenance plan

- **Triage:** aim to acknowledge new issues within a few business days (a best-effort target, not an SLA); reproduce with a minimal workflow fixture; label bugs, false positives, enhancements and docs.
- **Change discipline:** every behavior change gets a test and a changelog entry; keep rules conservative and document any threshold change. Use the PR template and CI.
- **Release cadence:** patch releases when real bugs/false positives justify them; minor releases for scoped roadmap items; keep `v0.1.x` honest about alpha status. No automatic fix PRs or writes from the CLI in the near term.
- **Security:** follow [`SECURITY.md`](../SECURITY.md); do not expose secrets in issues or runtime tokens; keep dependency surface small and review Dependabot updates.
- **Sustainability:** keep the core small enough for a solo maintainer. Prefer depth on maintainer problems and clear docs over a long rule list. Invite real contributors through well-scoped issues, review their work on merit and never ghost-write or misattribute contributions.
- **If demand does not materialize:** keep it as a maintained small tool or explicitly archive it; do not inflate claims to fit a program.

### 6.11 Limitations and risks (say these plainly)

- RunnerLedger is `v0.1.0` alpha, not production-ready or a compliance/security audit.
- Static analysis reads YAML only; it does not resolve arbitrary expressions, remote reusable workflows, composite actions or organization-level rulesets, and it may miss script-level optimizations.
- Runtime figures are **estimates** from public API data and standard list prices with per-job rounding. Private repos, included minutes, larger runners, discounts, taxes and billing differences can change the real bill. GitHub API rate limits and pagination caps apply.
- No SARIF output, GitHub App, auto-fix PRs or hosted SaaS in this version. The HTML report is self-contained with inline CSS/JS, but reports may include repository/workflow text and should be reviewed before publishing.
- Read-only runtime smoke tests on public repositories are recorded in [`docs/verification.md`](verification.md), including a partial-data case. Public CI on Python 3.11–3.13 and broad field validation are not yet verified in this checkpoint; test them before claiming them.
- The demo is synthetic. The project has no external adoption yet.

### 6.12 Short additional-information answer

I am preparing RunnerLedger as a focused, local-first maintainer tool and would use Codex to increase the quality and reliability of maintenance — reproducing issues, adding regression tests, reviewing changes and keeping documentation honest — while retaining human review and a small, read-only security boundary. I am applying only after the project has a public repository, a real release and active maintenance evidence, and I will report its adoption truthfully, including if it is still small.

## 7. Evidence links to add after publication

Use this table as the final fact-check before submitting. Only replace a placeholder with a URL that resolves publicly and supports the exact claim.

| Claim to support | Evidence to add | Placeholder / current status | How to capture |
| --- | --- | --- | --- |
| Public project exists | GitHub repository URL; public maintainer profile | `[REPO_URL]`, `[PUBLIC_PROFILE_URL]` — not yet available | Publish repository and set profile visibility public |
| Maintainer identity and role | Public GitHub profile showing contribution/ownership context | `[PUBLIC_PROFILE_URL]` | Add any real prior OSS work; do not claim others' projects |
| Working software and install path | Tagged release page and package/source install URL | `[RELEASE_URL]`, `[PYPI_URL]` — pending publication | Tag `v0.1.0`; publish PyPI only if actually uploaded, otherwise link source install |
| Tests pass in public CI | Default-branch CI run URL for Python 3.11–3.13 | `[CI_URL]` — workflow exists locally, not yet run publicly | Push public repo, confirm all matrix jobs green |
| Real demo artifact | Hosted HTML demo URL generated from synthetic fixture | `[DEMO_URL]` — pending GitHub Pages | Publish `docs/index.html`; label "synthetic demo repo" |
| Transparent rules and scoring | [`docs/rules.md`](rules.md) and [`docs/architecture.md`](architecture.md) | Present locally; link after publication | Keep docs in sync with code |
| License | [`LICENSE`](../LICENSE) (MIT) | Present locally | Link from application if requested |
| Maintained actively | Public commit history, issues/discussions, PR review, changelog, release history | `[ISSUE_FEEDBACK_URL]`, `[PR_URL]`, `[RELEASE_URL]` — no public activity yet | Let real activity accumulate; link only actual items |
| Real usage / feedback | Public issues or discussions with permission; real external PRs; voluntary testimonials | `[FEEDBACK_URL]` — none verified yet | Ask users for permission; quote accurately; never invent |
| No fabricated metrics | Honest status in README and application; public repository history | `[REPO_URL]` | Keep claims consistent across README, release notes and application |

Internal evidence already available in the repository: [`README.md`](../README.md), [`docs/architecture.md`](architecture.md), [`docs/rules.md`](rules.md), [`CHANGELOG.md`](../CHANGELOG.md), [`LICENSE`](../LICENSE), [`docs/demo-report.md`](demo-report.md), [`src/runnerledger/`](../src/runnerledger), [`tests/`](../tests), [`examples/demo-repo`](../examples/demo-repo), [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). These are supporting local artifacts, not replacements for a public repository and public CI.

## 8. Go / no-go gate before pressing submit

- [ ] Official page and terms re-read on submission day; program snapshot above updated.
- [ ] Repository and public profile URLs are public and load without login.
- [ ] README badges, PyPI link, Pages link, install commands and release links all resolve; no placeholder remains.
- [ ] `v0.1.0` tag/release is real; CI is green on the default branch for Python 3.11–3.13; `[CI_URL]` recorded.
- [x] Runtime mode has a real, sanitized smoke-test record in [`docs/verification.md`](verification.md) (public repositories; no token or private workflow content recorded).
- [ ] Every number in the application matches a dated artifact; synthetic demo is labeled synthetic; no adoption claim is unverified.
- [ ] Maintainer story includes only real roles and contributions.
- [ ] There is at least some real public maintenance/feedback evidence; if not, wait and keep building rather than submitting a placeholder or inflated story.
- [ ] Plan for Codex/ChatGPT use is concrete, privacy-conscious and human-reviewed.
- [ ] Submission saved with date and exact text for follow-up consistency.

**Bottom line:** RunnerLedger has a useful, honest local alpha and a coherent Codex use case. It has not yet earned the public adoption/maintenance signals the program looks for. Publish, get real feedback, keep the evidence trail clean, then apply for the chance at the six-month ChatGPT Pro benefit — without treating selection as guaranteed.
