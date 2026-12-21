# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-21

Initial early-alpha release for a new project; no adoption or usage scale is claimed.

### Added

- `runnerledger scan` with terminal, Markdown, JSON (schema 1.0) and self-contained HTML reports.
- 12 static rules (`RL000`, `RL101`–`RL111`) for cost, reliability and security hygiene.
- Optional read-only GitHub Actions runtime analysis (`--runtime owner/repo`): estimated billable minutes and USD, failure/retry statistics, per-workflow and per-job breakdowns, and 6 runtime findings (`RT201`–`RT206`).
- Transparent heuristic 0–100 health score with per-rule deduction caps, letter grades and a documented formula.
- TOML configuration (`runnerledger init`), ignore rules/workflows, configurable rates and score threshold, and a local GitHub API response cache with `--no-cache` opt-out.
- GitHub composite Action, plus CI, PR and release workflows. The release workflow builds distributions and creates a GitHub release; it does not publish to PyPI.
- Unit tests using the standard library `unittest` (115 tests; the CI workflow is configured for Python 3.11–3.13).

### Documentation

- Documented every rule's exact trigger, weight, severity and fix in [docs/rules.md](docs/rules.md), with scoring and runtime accounting assumptions.
- Added status and limitation notes: static analysis is heuristic, and runtime cost figures are estimates from public API job data and configurable rates.

### Known limitations

- Static rules read workflow YAML only and use conservative pattern checks; they can miss issues or flag suspicious patterns.
- Runtime figures are estimates from GitHub API job data and configured list prices, not a billing statement. Self-hosted/larger runners, included minutes and discounts are not modeled.
- No SARIF output, baseline/compare mode, GitHub App, or automatic fix PRs yet.
- The composite Action does not automatically inject `${{ github.token }}`; pass `token` explicitly for authenticated runtime analysis.

[0.1.0]: https://github.com/mxuende/runnerledger/releases/tag/v0.1.0
