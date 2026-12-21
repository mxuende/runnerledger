# Security Policy

## Supported versions

RunnerLedger is pre-1.0. Security fixes are made on the latest `main` and the most recent `0.x` release.

## Reporting a vulnerability

Please **do not** open a public issue for security vulnerabilities. Use GitHub's private vulnerability reporting on this repository (Security → Advisories → Report a vulnerability). Include a description, reproduction steps, affected version/commit, and impact. You can expect an initial acknowledgement within a few days.

## Security model

- Static analysis reads local workflow YAML with `yaml.safe_load` and performs no network requests.
- Runtime analysis uses read-only HTTP `GET` requests to `https://api.github.com` (the CLI's fixed GitHub API endpoint). There is no code path that modifies repositories, workflows, issues or releases.
- Tokens are read from `--token`, `GITHUB_TOKEN` or `GH_TOKEN`, sent only in the `Authorization` header to the GitHub API, and are never written to reports, caches or logs. API responses cached under `cache_dir` (default `.runnerledger/cache`) contain response bodies and timestamps, not the token. A relative `cache_dir` is resolved from the current working directory.
- Reports may contain repository names, workflow/job names and command lines from workflow files. Treat reports generated from untrusted repositories as untrusted input and review before publishing.
- HTML reports escape dynamic values and include no external scripts or assets. Markdown and terminal output should still be treated as untrusted text when generated from untrusted repositories.
- For fork pull requests, do not expose secrets to runtime mode; use a read-only token. The composite Action passes a token only when the `token` input is supplied; otherwise the CLI falls back to `GITHUB_TOKEN` or `GH_TOKEN` if present in the environment. It does not automatically receive `${{ github.token }}`.

## Scope

In scope: command/HTML injection through workflow content, token leakage, cache poisoning across repositories, unsafe YAML handling, dependency vulnerabilities.

Out of scope: the accuracy of GitHub's billing or RunnerLedger's cost estimates, third-party actions' own security, and findings missed by conservative or heuristic static rules. Runtime cost figures are estimates based on GitHub API job data and configured rates, not a billing statement.

## Limitations

RunnerLedger is not a full security scanner. Static rules use limited pattern checks (for example, `RL105` does not flag every non-SHA ref, `RL110` checks only whether `permissions` is declared, and `RL111` is text matching). See [docs/rules.md](docs/rules.md) for triggers and known limitations.
