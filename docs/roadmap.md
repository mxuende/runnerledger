# Roadmap

RunnerLedger is intentionally small. The roadmap favors depth on a few maintainer problems over a long rule list. Items under Next and Later are plans, not commitments, and are not implemented in v0.1.0.

## Now (v0.1)

RunnerLedger v0.1.0 is an early alpha for a new project. It includes:

- Static rules `RL000`, `RL101`–`RL111`.
- Optional read-only runtime analysis with `RT201`–`RT206`.
- Terminal, Markdown, JSON (schema 1.0) and self-contained HTML reports.
- Composite GitHub Action, plus CI, PR and release workflows.
- Transparent heuristic scoring and TOML configuration.

Known limitations of this release are documented in [README.md](../README.md#project-status) and [rules.md](rules.md#status-and-limitations): static analysis is pattern-based, and runtime cost figures are estimates from GitHub API job data and configured list rates, not a billing statement.

## Next (v0.2)

- SARIF output for GitHub code scanning.
- `--baseline` / `--compare` to show score and finding deltas between runs.
- More precise cache detection for `actions/setup-*` and package-manager caches.
- Configurable rule weights and per-workflow overrides.
- Better Windows/Linux/macOS classification for self-hosted labels.

## Later

- GitHub App / checks integration.
- Suggested patch PRs for safe, mechanical fixes (concurrency, timeout, permissions).
- Organization-level rollups.
- Rule-authoring guide and plugin interface.

## Non-goals

- A hosted SaaS dashboard or telemetry.
- Replacing full security scanners (CodeQL, zizmor, actionlint).
- Writing to repositories from the CLI.

Priorities may change based on real issue reports. If a rule is noisy or a report is unclear, open an issue with a minimal workflow.
