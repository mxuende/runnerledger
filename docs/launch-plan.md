# Launch and growth plan

> **Status date:** 2026-12-21. RunnerLedger `v0.1.0` alpha is **publicly available** at https://github.com/mxuende/runnerledger. The first public CI run is green (https://github.com/mxuende/runnerledger/actions/runs/50777392011), the synthetic demo is hosted at https://mxuende.github.io/runnerledger/, and the release is at https://github.com/mxuende/runnerledger/releases/tag/v0.1.0. The package is **not published to PyPI**; install from source. No external adoption, stars, downloads, contributors or feedback are verified yet. Everything below is a plan or a dated self-check, not a record of adoption.

## 1. Objective and guardrails

**Objective:** put RunnerLedger in front of maintainers who feel GitHub Actions cost and fragility pain, earn real feedback and usage, and build a truthful public maintenance record. A possible later step is applying for OpenAI Codex for Open Source (the official program page describes 6 months of ChatGPT Pro for selected maintainers); that application is a downstream outcome, not the reason to fake growth.

**Guardrails:**

- RunnerLedger is an early alpha (`v0.1.0`). Say so plainly.
- Every public claim must be reproducible from the public repository or clearly labeled as an estimate or plan.
- The synthetic demo is synthetic. It is not a customer, a testimonial or a savings case study.
- Never buy or fabricate stars, users, contributors, downloads, reviews, testimonials or usage logs.
- Follow each community's rules and disclose that you are the author. If a community disallows self-promotion, do not post there.
- Measure real feedback and maintenance; do not optimize for vanity numbers.

### Current honest baseline (public alpha, 2026-12-21)

| Item | Actual status |
| --- | --- |
| Public repository / release / PyPI / hosted demo | Public repository live; `v0.1.0` tag/release created; GitHub Pages synthetic demo live; PyPI not published |
| Public users, stars, downloads, contributors, testimonials | None verified; do not claim any |
| Local tests | 115 tests passed on Python 3.14.8 with bundled PyYAML 6.0.5 (includes dedicated CLI, analyze and renderer tests) |
| Self-scan | 3 workflows, 0 findings, 100/A "Healthy" (static only) |
| Synthetic demo | 2 intentionally flawed workflows, 20 findings (1 critical, 10 medium, 9 low), 56/D "At risk" (static only) |
| Public CI on Python 3.11–3.13 | Green on run `50777392011`: test jobs for 3.11, 3.12 and 3.13 plus demo-report |
| Runtime live API smoke test | Read-only public-repo smoke tests recorded in [`docs/verification.md`](verification.md): `actions/toolkit` 20 runs/24 jobs complete; `cli/cli` partial on one job-fetch network error |

## 2. Pre-launch gate (T−7 to T−0)

Do not announce until every required item is checked. Mark a box only with a live artifact or a real command result.

### 2.1 Product and release

- [x] Verify the package builds and installs from a clean environment; test the documented source-install and console-script paths. Local wheel build and clean-venv install recorded in [`docs/verification.md`](verification.md).
- [x] Run `runnerledger scan . --no-color` and `runnerledger scan examples/demo-repo --no-color` from the release candidate; record actual output and version (3 workflows / 0 findings / 100 A; demo 2 workflows / 20 findings / 56 D).
- [x] Live, read-only `--runtime` smoke tests were run against public repositories and recorded in [`docs/verification.md`](verification.md); repeat on the release candidate and confirm no token appears in reports or cache. Use a read-only token and do not publish private workflow details.
- [x] Decide the PyPI path before launch: **not published to PyPI**; README has no PyPI badge and documents source install only. `pyproject.toml` remains the package metadata.
- [x] Tag and publish `v0.1.0` with release notes grounded in [`CHANGELOG.md`](../CHANGELOG.md). Record `https://github.com/mxuende/runnerledger/releases/tag/v0.1.0`.
- [x] CLI tests are present locally (`tests/test_cli.py`, 13 tests) alongside analyze, config, GitHub client, renderer, rule, runtime, scoring and workflow tests; keep the claim scoped to the 115 local tests rather than claiming exhaustive coverage.

### 2.2 Verification and repository hygiene

- [x] Public repository is visible, default branch is clean, and CI is green for Python 3.11, 3.12 and 3.13. Record `https://github.com/mxuende/runnerledger/actions/runs/50777392011`.
- [x] README badges, links, install commands, GitHub Action example and hosted demo URL resolve; no link placeholder remains in user-facing docs.
- [x] GitHub description, homepage and topics are set; public maintainer profile is visible. Social preview image is not uploaded yet.
- [ ] Issues, Discussions, private vulnerability reporting and the contact method in [`CODE_OF_CONDUCT.md`](../CODE_OF_CONDUCT.md) work.
- [ ] Add only genuine `good first issue` tasks, if any; do not manufacture busywork to look active.
- [x] Publish the synthetic demo report to GitHub Pages from the generated `docs/index.html`; label it clearly as a synthetic fixture. Verify `https://mxuende.github.io/runnerledger/`.
- [x] Produce a real screenshot from actual HTML output: `assets/dashboard.png` captured from the generated `docs/index.html` and labeled synthetic (see [`docs/launch-kit.md`](launch-kit.md)). A terminal screenshot remains optional.
- [ ] Check for accidental secrets, private repo names, personal paths or unverified claims in docs, reports and assets.

### 2.3 Content and community preparation

- [ ] Choose the launch day and confirm every link in the channel drafts resolves.
- [ ] Read the current rules/guidelines for Hacker News, each subreddit, V2EX, dev.to and any other community before posting; record whether self-promotion is allowed.
- [ ] Test the 60–90 second demo script end to end and time it.
- [ ] Prepare short answers to likely questions: Why not actionlint/zizmor/CodeQL? Are runtime numbers exact? What about false positives? Why another Actions tool? What is not supported? Is it production-ready? (Answers: complements existing tools; estimates not a bill; rules are conservative and need feedback; early alpha.)
- [ ] Set up a simple feedback tracker (issues/discussions plus a private spreadsheet is enough) with columns: date, channel, person/thread, request, reproduction, status, response, resulting PR/release.
- [ ] Decide who responds to comments during launch week; if solo, keep the launch small enough to reply thoughtfully.

## 3. Positioning and message

**Audience:** open-source maintainers and small teams who own GitHub Actions workflows and want a quick, local read on cost and fragility without a SaaS account.

**One-liner:** *A maintainer-first ledger for GitHub Actions — find wasted minutes, fragile workflows and cost-saving fixes from local YAML and optional read-only run history.*

**What is different:** it combines 12 conservative static rules with optional runtime estimates and 6 runtime findings in one small Python CLI, with a transparent 0–100 score and terminal/Markdown/JSON/HTML output. It is read-only, local-first, has no telemetry and one runtime dependency (`PyYAML`). It complements linters and security scanners rather than replacing them.

**What we can say at launch:** the tool is real and tested locally; it is an early alpha; static mode needs no token; runtime mode is optional and read-only; the demo is a synthetic fixture; feedback on false positives and thresholds is welcome.

**What we must not say:** "production-ready", "widely used", "critical infrastructure", "saves X%", "used by N teams", "guaranteed accurate bill", "replaces actionlint/CodeQL/zizmor", or anything implying OpenAI affiliation or selection for a program.

**Call to action:** run it on a repository you own, tell us the workflow pattern that produced a noisy or missed finding, and open a minimal reproduction if something looks wrong.

## 4. Launch channels and sequencing

Space posts out. Do not paste the same announcement into every channel on the same day. A channel is optional if its rules disallow this kind of post or if the maintainer cannot respond there.

| Timing | Channel | Audience / angle | Notes |
| --- | --- | --- | --- |
| Day 0 | GitHub Release + repo | Existing visitors and the canonical record | Publish `v0.1.0` notes, quick start, limitations and feedback link. Pin a short Discussions post if enabled. |
| Day 2 | Show HN | Developers and OSS maintainers | Maker post; plain, specific, no hype. Link `https://github.com/mxuende/runnerledger` and `https://mxuende.github.io/runnerledger/`; answer technical questions in thread. |
| Day 4 | V2EX | Chinese developers | Chinese summary under a suitable node such as 分享创造; disclose author; ask for rule/threshold feedback. |
| Day 7 | Reddit r/devops | DevOps practitioners | Only if current subreddit rules permit; value-first text post, disclose author. |
| Day 10 | dev.to | Developers searching for Actions cost/CI hygiene | Tutorial with reproducible commands on the synthetic demo; no invented savings. |
| Day 14 | Reddit r/github | GitHub users/maintainers | Only if rules permit and earlier feedback gives something concrete to discuss; do not duplicate the r/devops post verbatim. |
| Optional | X / LinkedIn / Mastodon | Maintainers in your own network | One short post with real screenshot and alpha disclosure; no mass DMs or unsolicited mentions. |

### 4.1 GitHub Release announcement

**Title:** RunnerLedger v0.1.0 — initial alpha

**Body:**

> RunnerLedger v0.1.0 is the first public alpha of a local-first, read-only CLI for auditing GitHub Actions cost and workflow fragility.
>
> It includes 12 conservative static rules, optional read-only runtime estimates and 6 runtime findings, a transparent 0–100 score, terminal/Markdown/JSON/HTML reports, a TOML config and a composite GitHub Action. Static analysis needs no token and makes no network requests. Runtime mode uses GET-only requests. No telemetry, no SaaS account, one runtime dependency.
>
> Start with the [quick start](https://github.com/mxuende/runnerledger#quick-start) or inspect the [synthetic demo](https://mxuende.github.io/runnerledger/). This is early software: runtime numbers are estimates, static rules are intentionally conservative, and SARIF/GitHub App/auto-fix are not included yet.
>
> I am looking for real maintainer feedback: which findings are noisy, which workflow patterns are missed, and whether the score/thresholds make sense. Please open an issue with a minimal workflow if you can.

### 4.2 Show HN draft

**Title:** Show HN: RunnerLedger – a local-first ledger for GitHub Actions cost and fragility

**First comment / body:**

> I built RunnerLedger, a small read-only CLI for maintainers who want to see where GitHub Actions minutes and reliability go without adding a SaaS account.
>
> It scans workflow YAML with 12 conservative static rules and can optionally pull recent runs/jobs via read-only GitHub API GETs to estimate billable minutes and flag failures, retries, concentrated cost and slow workflows (6 runtime findings). It produces terminal, Markdown, JSON or self-contained HTML reports and a transparent 0–100 heuristic score.
>
> It is v0.1.0 alpha. Static mode needs no token and makes no network calls; runtime mode is optional and estimates costs from standard rates, so it is not a billing statement. The public demo is a synthetic intentionally flawed fixture, not a real customer or a savings claim.
>
> I would especially value feedback on false positives, rule thresholds and whether the static/runtime split is useful. Code is at https://github.com/mxuende/runnerledger; demo at https://mxuende.github.io/runnerledger/. I am the author and will answer questions here.

### 4.3 Reddit r/devops draft

**Title:** I built a local-first CLI to audit GitHub Actions cost and fragility (open-source alpha)

**Body:**

> Hi r/devops — I am the author of RunnerLedger, a small read-only CLI for maintainers who own GitHub Actions workflows.
>
> The problem I kept running into: YAML hygiene, run history and CI spend are usually inspected separately. RunnerLedger scans local workflow YAML against 12 conservative rules and optionally adds read-only runtime estimates (billable minutes, failure rate, retries, concentration, slow jobs) with 6 runtime findings. It outputs terminal/Markdown/JSON/HTML and a transparent score.
>
> It is early alpha (v0.1.0). Static mode has no token/network; runtime mode is GET-only and estimates using standard rates, not an actual bill. No telemetry, no SaaS, one runtime dependency. The demo is a synthetic fixture, not a real customer.
>
> Feedback welcome on noisy/missed rules, runtime estimation assumptions and what would make this useful in a real maintainer workflow. Repo: https://github.com/mxuende/runnerledger, synthetic demo: https://mxuende.github.io/runnerledger/. Please follow subreddit rules; I will answer questions here.

*Before posting: check the subreddit's current self-promotion rules and whether prior participation or mod approval is required. If not allowed, skip it.*

### 4.4 Reddit r/github draft

**Title:** RunnerLedger v0.1.0 alpha — read-only audit for GitHub Actions workflows

**Body:**

> I released an early alpha of RunnerLedger, a local-first Python CLI that checks GitHub Actions workflow YAML for cost, reliability and security hygiene issues. It has 12 static rules and optional read-only runtime estimates from recent Actions runs/jobs, plus terminal/Markdown/JSON/HTML reports and a transparent score.
>
> It is deliberately small: no telemetry, no SaaS account, no workflow writes, one runtime dependency. It is not production-ready and runtime figures are estimates, not a bill. The demo is synthetic.
>
> If you maintain workflows, I would appreciate feedback on false positives and missing checks: https://github.com/mxuende/runnerledger. Synthetic demo: https://mxuende.github.io/runnerledger/. Author here; happy to answer questions.

### 4.5 V2EX draft (Chinese)

**Title:** [分享创造] RunnerLedger：本地优先的 GitHub Actions 成本与脆弱性审计 CLI（v0.1.0 alpha）

**Body:**

> 大家好，我是 RunnerLedger 的作者。它是一个本地优先、只读的 Python CLI，用来帮开源维护者检查 GitHub Actions 的成本和脆弱性问题。
>
> 目前包含 12 条保守的静态规则（`RL000`、`RL101`–`RL111`），覆盖缓存、超时、并发、权限、矩阵、可变 Action 引用、`pull_request_target` 风险等；还可以通过 `--runtime owner/repo` 只读获取近期 runs/jobs，给出按 job 取整的分钟数估算、失败率/重跑/耗时集中度等 6 条运行规则。输出支持终端、Markdown、JSON 和自包含 HTML，并给出公式公开的 0–100 启发式评分。
>
> 设计上尽量克制：静态模式不联网、不需要 token；运行模式只发 GET 请求，不写仓库；无遥测、无 SaaS 账号，运行时只依赖 PyYAML。它不替代 actionlint、CodeQL 或 zizmor，也不是账单系统，运行费用只是按标准费率和 API 数据估算。
>
> 当前是 `v0.1.0` alpha，刚公开发布，还没有真实用户数据或案例；仓库里的 demo 是故意构造的合成示例（56/D、20 条发现），不是客户案例。想请大家帮忙看看：规则阈值是否合理、哪些误报最烦、还缺哪些维护者真正需要的检查。仓库：https://github.com/mxuende/runnerledger，合成 demo：https://mxuende.github.io/runnerledger/。我会在帖子里回复技术问题。

### 4.6 dev.to article draft

**Title:** How much is your GitHub Actions matrix costing? A local audit with RunnerLedger

**Draft outline:**

1. Start with a common pattern: a matrix plus unpinned actions and no cache/timeout. Do not claim a real bill; use the synthetic `examples/demo-repo`.
2. Show the local commands:
   `python -m pip install -e .` then `runnerledger scan examples/demo-repo --no-color`.
3. Explain the observed synthetic result: 2 workflows, 20 findings, 56/100 grade D, static only. Show one finding (for example `RL111` or `RL106`) and its suggested fix.
4. Explain static vs runtime mode: static is YAML only; runtime is optional GET-only estimates using standard rates and per-job rounding; not a billing statement.
5. Show how to generate HTML and how to run on a real repo the reader owns.
6. State limitations plainly: alpha, conservative rules, no expression/remote reusable workflow resolution, no SARIF/App/auto-fix.
7. Ask for feedback with a minimal workflow reproduction; link `https://github.com/mxuende/runnerledger` and `https://mxuende.github.io/runnerledger/`. Do not include fabricated before/after savings; only publish measured results from a repo you control after actually measuring them.

### 4.7 Optional GitHub Discussions welcome post

**Title:** What should RunnerLedger get right first?

> v0.1.0 is live as an early alpha. I would like feedback from maintainers: which workflow patterns produce noisy findings, what runtime estimate assumptions look wrong, and which one improvement would make the tool useful in your repo? Minimal workflow reproductions are especially helpful. Please follow the issue templates and avoid posting tokens or private workflow content.

## 5. 30-day cadence

Dates are relative to launch day (Day 0 = public `v0.1.0` release). Keep the cadence small enough for a solo maintainer. A weekly rhythm of Monday triage, Wednesday docs/tests and Friday release-only-if-ready is enough; skip a release if there is nothing real to ship.

| Days | Focus | Actions | Evidence to record |
| --- | --- | --- | --- |
| −7 to −1 | Readiness | Complete pre-launch gate, verify links, test demo script, check community rules. | Public repo, green CI, release candidate, verified links. |
| 0 | Launch on GitHub | Publish release and pinned Discussions post; verify links and install in a clean environment. | `https://github.com/mxuende/runnerledger/releases/tag/v0.1.0`, `https://github.com/mxuende/runnerledger/actions/runs/50777392011`, `https://mxuende.github.io/runnerledger/`. |
| 1–2 | Monitor and Show HN | Reply to every substantive comment; fix broken links/docs immediately; post Show HN on Day 2 if ready. | HN thread URL, issues opened, fixes made. |
| 3–4 | Triage and V2EX | Label and reproduce reports; post Chinese summary on V2EX on Day 4 if allowed; do not argue with criticism. | Issue links, reproduction status, V2EX thread. |
| 5–7 | FAQ and Reddit | Turn repeated questions into docs/FAQ; post r/devops on Day 7 only if rules allow and you can respond. | FAQ diff, thread URL, real feedback count. |
| 8–10 | dev.to tutorial | Publish reproducible synthetic-demo walkthrough; no invented savings; respond to comments. | Article URL, corrected docs, issues. |
| 11–14 | First patch decision | Fix real bugs/false positives with tests; release `v0.1.1` only if warranted; post r/github only if rules allow and it adds value. | Changelog, PR/commit, release URL, issue closures. |
| 15–21 | Learn and document | Ask a few maintainers (with permission) to try it on repos they own; write honest notes; add rule fixtures from real reports; publish a feedback digest. | Consented feedback, new tests, docs updates. |
| 22–28 | Second patch window | Ship only verified improvements; check runtime estimation questions; review security/dependency items. | Release notes, tests, open issues with status. |
| 29–30 | Review | Compare actual metrics to targets; update application evidence sheet; decide whether to apply now or keep building. | Dated metrics snapshot, go/no-go checklist. |

**Weekly operating rhythm:** Monday triage and label; Wednesday docs/tests/rule fixtures; Friday release only if a real fix is ready. Aim to acknowledge new issues within a few business days, but do not promise an SLA you cannot keep.

## 6. Honest success metrics

Targets below are **planned goals for the first 30 days after public launch**, not current results. Record actuals from public artifacts; if a target is missed, report the real number. Stars and downloads may be observed and logged, but they are not the definition of success.

| Metric | Baseline (2026-12-21) | 30-day target (plan) | How measured |
| --- | ---: | ---: | --- |
| Public release | 0 | 1 (`v0.1.0`) | Release page `https://github.com/mxuende/runnerledger/releases/tag/v0.1.0` |
| CI green on Python 3.11–3.13 | 0 public runs | All matrix jobs green | `https://github.com/mxuende/runnerledger/actions/runs/50777392011` |
| Substantive feedback items | 0 | 10 | Issues, Discussions, meaningful comments (deduplicate, exclude spam) |
| External bug reports with reproduction | 0 | 3 | Issues with minimal workflow/command/output |
| External contributor PR merged | 0 | 1 (stretch) | Merged PR by an external contributor; never ghost-written |
| External repositories voluntarily scanned | 0 | 5 | Consented self-reports or public issues; no unsolicited scraping |
| Maintainers reporting at least one useful fix | 0 | 2 | Consented, attributable feedback or public issue; no invented testimonials |
| Docs/FAQ improvements from feedback | 0 | 3 | Diffs/commits |
| Fabricated metrics | 0 | 0 | Always zero |

**Qualitative success:** a maintainer can explain what RunnerLedger found and why; false positives are reproducible and actionable; at least one external user returns with a follow-up; an external contributor can make a small change using the contributing guide. **Application readiness (later):** public repo and profile, green CI, real tag/release, several weeks of visible triage/review/release activity, and real usage or clear ecosystem usefulness. There is no published star threshold to game; the official page does not state one.

## 7. Follow-up loops

1. **Feedback → fix loop:** issue template → label (`bug`, `false-positive`, `enhancement`, `docs`) → minimal workflow fixture → failing test → fix → changelog → patch release → reply with what changed. Close duplicates kindly and link the canonical issue.
2. **Question → docs loop:** when two or more people ask the same thing, add it to README/FAQ/rules docs rather than repeating long replies. Keep docs aligned with actual behavior.
3. **User research loop:** invite 5–10 maintainers with relevant workflows (not a mass blast). Ask permission before scanning a repo they own; share findings privately first; never include private workflow content in public posts without explicit consent.
4. **Release loop:** patch releases for real bugs/false positives, minor releases for scoped roadmap items, semantic versioning and Keep a Changelog format. Run tests, self-scan and demo generation before tagging. No release merely to look busy.
5. **Application loop:** after each milestone, update [`docs/codex-oss-application.md`](codex-oss-application.md) with live links and actual numbers. Re-read the official program page and terms on submission day. Apply only when the public evidence exists; never ask for upvotes as a favor.
6. **Security loop:** use [`SECURITY.md`](../SECURITY.md); keep vulnerability details private until coordinated disclosure; never publish tokens or private workflow data in issues, screenshots or reports.

## 8. What not to do (and why it backfires)

- **No bought stars, followers, forks or downloads.** Do not buy or trade engagement. Reviewers and maintainers can compare growth with account histories, commit/issue quality and repository age; purchased engagement is easy to spot, violates platform/community rules and turns the application's "usage" signal into a liability.
- **Do not create fake users, contributors, issues, PRs or testimonials.** Sockpuppets and astroturfing are dishonest, can breach GitHub and program terms, and collapse under a single question about the contribution. An empty external-contributor count is better than a fabricated one.
- **Do not fabricate usage logs, CI results, benchmarks, savings, downloads or security audits.** Claims must match what anyone can reproduce from the repo. One invented number contaminates every true claim and gives a reviewer a reason to reject the application and distrust the project.
- **Do not vote-brigade or ask friends to upvote/comment.** Coordinated voting is against most community rules, is detectable, and produces hollow feedback that does not improve the tool.
- **Do not spam crossposts or mass-DM maintainers.** It gets posts removed, accounts restricted and the project labeled as spam. Post only where rules allow and where you can engage.
- **Do not claim "production-ready", "critical", "widely used" or OpenAI affiliation/selection.** These are unverified and misrepresentation can end consideration. Say "early alpha, seeking feedback" until reality changes.
- **Do not hide limitations or argue with every critic.** Acknowledge scope, reproduce the issue, fix what is real, and say what is not planned. Credibility compounds; defensiveness does not.

**Why this matters for the Codex for OSS application:** the official page says reviewers look at repository usage, ecosystem importance and evidence of active maintenance. Fake signals poison the exact evidence they ask for, and platform/program terms may prohibit manipulation. Even if fake numbers passed an automated filter, they would not survive human review or build a real user base. Honest small numbers plus visible maintenance are a stronger foundation than inflated ones.

## 9. If launch feedback is negative or quiet

- **"Not another Actions linter":** agree that linters and security scanners exist; explain the narrow combination (static + optional read-only runtime estimates + transparent score) and ask what would make it useful. Do not claim superiority.
- **"Your estimate differs from my bill":** explain per-job rounding, standard configurable rates and API-window limits; ask for a sanitized example and treat it as a docs/test improvement. Never claim the estimate is a billing statement.
- **"Rule X is noisy/missed":** reproduce with a minimal workflow, check whether it is intentional conservatism, add a fixture/test or document the limitation. Thank the reporter.
- **Post removed for self-promotion:** accept the moderation decision, do not repost or evade rules, and focus on channels that allow it.
- **No traction:** keep improving based on real feedback, ask a small number of relevant maintainers directly, and delay the application. A quiet launch is data, not a reason to manufacture signals.
