"""Small helpers shared by tests."""

from __future__ import annotations

import contextlib
import shutil
import uuid
from pathlib import Path

from runnerledger.workflows import parse_workflow_text

SHA = "a" * 40
WORKFLOW_PATH = ".github/workflows/test.yml"


@contextlib.contextmanager
def temp_dir():
    """A temporary directory whose cleanup tolerates Windows sandbox quirks."""

    root = Path(__file__).resolve().parent.parent / ".testtmp"
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"runnerledger-test-{uuid.uuid4().hex[:8]}"
    path.mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def workflow(text: str):
    """Parse YAML text into a Workflow for rule-level tests."""

    return parse_workflow_text(text, WORKFLOW_PATH)


def write_workflow(root: Path, text: str, name: str = "ci.yml") -> Path:
    path = root / ".github" / "workflows" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


CLEAN_WORKFLOW = f"""\
name: CI
on:
  push:
    branches: [main]
permissions:
  contents: read
concurrency:
  group: ci-${{{{ github.ref }}}}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@{SHA}
      - uses: actions/setup-node@{SHA}
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm test
"""
