# Contributing to RunnerLedger

Thanks for considering a contribution. This project values small, well-tested changes that keep the tool predictable and useful for maintainers. RunnerLedger is a new early-alpha project; please avoid claims of adoption, usage scale, or billing accuracy in docs and issue reports unless they are backed by evidence.

## Development setup

```bash
git clone https://github.com/mxuende/runnerledger.git
cd runnerledger
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Run the test suite (the same `unittest` discovery command used in CI):

```bash
PYTHONPATH=src python -m unittest discover -s tests -t . -v
```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "src;."
python -m unittest discover -s tests -t . -v
```

Optional checks: `ruff check .` and `python -m compileall -q src tests`. You can also self-scan this repository with `runnerledger scan . --no-color` after installing.

## Adding a rule

1. Add a `@rule("RLxxx", title, category, weight, description)` function in `src/runnerledger/rules.py`.
2. Return findings via `_finding(...)`; `run_rules()` fills rule id/title/category/weight/docs URL.
3. Add positive and negative tests in `tests/test_rules.py`.
4. Document the rule in `docs/rules.md` with a `## RLxxx` heading (the docs URL anchors depend on it), including its trigger, weight, severity and a concrete fix.
5. Keep it conservative: skip workflows with `parse_error` and any case you cannot reason about confidently. Document known pattern limits rather than overstating coverage.

Runtime rules live in `src/runnerledger/runtime.py` and should include a weight and documented threshold. Update [docs/rules.md](docs/rules.md) and, if scoring or reporting changes, [docs/architecture.md](docs/architecture.md) and the README.

## Pull requests

- Keep one logical change per PR.
- Add tests for behavior changes and bug fixes.
- Update `README.md` / `docs/` when user-facing behavior changes.
- Run the full test suite and `runnerledger scan . --no-color` locally.
- Keep docs factual: runtime figures are estimates from API job data and configured rates, and static rules are heuristics.
- By contributing, you agree your changes are licensed under the MIT License.

## Reporting bugs

Use the issue templates. Include RunnerLedger version, Python version, OS, a minimal workflow YAML that reproduces the problem, and the exact command/output. Redact tokens and private repository data.

## Code of conduct

Participation is governed by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
