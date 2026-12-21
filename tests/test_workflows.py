"""Tests for workflow parsing and discovery."""

from __future__ import annotations

import unittest

from runnerledger.workflows import load_workflows, parse_workflow_text

from tests.helpers import CLEAN_WORKFLOW, SHA, temp_dir, workflow


class ParseWorkflowTests(unittest.TestCase):
    def test_parses_normalized_model(self) -> None:
        parsed = workflow(CLEAN_WORKFLOW)
        self.assertIsNone(parsed.parse_error)
        self.assertEqual(parsed.name, "CI")
        self.assertEqual(parsed.trigger_names, ["push"])
        self.assertIsNotNone(parsed.concurrency)
        self.assertEqual(parsed.permissions, {"contents": "read"})
        job = parsed.jobs["test"]
        self.assertEqual(job.runs_on, ["ubuntu-latest"])
        self.assertEqual(job.timeout_minutes, 15)
        self.assertEqual(len(job.steps), 4)
        self.assertEqual(job.steps[0].uses, f"actions/checkout@{SHA}")
        self.assertEqual(job.steps[1].with_.get("cache"), "npm")

    def test_pyyaml_boolean_on_key_is_normalized(self) -> None:
        parsed = workflow("name: X\non: [push, pull_request]\njobs: {}\n")
        self.assertEqual(sorted(parsed.events), ["pull_request", "push"])
        self.assertNotIn(True, parsed.events)

    def test_invalid_yaml_returns_parse_error(self) -> None:
        parsed = workflow("name: [unclosed\non: push\n")
        self.assertIsNotNone(parsed.parse_error)
        self.assertIn("YAML", parsed.parse_error or "")
        self.assertEqual(parsed.jobs, {})

    def test_non_mapping_document_returns_parse_error(self) -> None:
        parsed = workflow("- just\n- a list\n")
        self.assertIn("mapping", (parsed.parse_error or "").lower())

    def test_empty_document_is_tolerated(self) -> None:
        parsed = workflow("")
        self.assertIsNone(parsed.parse_error)
        self.assertEqual(parsed.jobs, {})
        self.assertEqual(parsed.events, {})

    def test_name_falls_back_to_filename(self) -> None:
        parsed = parse_workflow_text("on: push\njobs: {}\n", ".github/workflows/build.yml")
        self.assertEqual(parsed.name, "build.yml")

    def test_runs_on_mapping_and_timeout_types(self) -> None:
        parsed = workflow(
            "on: push\njobs:\n  a:\n    runs-on:\n      group: big\n    timeout-minutes: '10'\n"
        )
        job = parsed.jobs["a"]
        self.assertEqual(job.runs_on, ["group:big"])
        self.assertIsNone(job.timeout_minutes)


class LoadWorkflowsTests(unittest.TestCase):
    def test_loads_yml_and_yaml_and_ignores_other_files(self) -> None:
        with temp_dir() as root:
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ci.yml").write_text(CLEAN_WORKFLOW, encoding="utf-8")
            (wf_dir / "nightly.yaml").write_text("name: Nightly\non: schedule\njobs: {}\n", encoding="utf-8")
            (wf_dir / "README.md").write_text("not a workflow", encoding="utf-8")
            loaded = load_workflows(root)
            self.assertEqual([item.path for item in loaded], [
                ".github/workflows/ci.yml",
                ".github/workflows/nightly.yaml",
            ])

    def test_ignore_matches_basename_and_path(self) -> None:
        with temp_dir() as root:
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ci.yml").write_text(CLEAN_WORKFLOW, encoding="utf-8")
            (wf_dir / "nightly.yaml").write_text("name: Nightly\non: schedule\njobs: {}\n", encoding="utf-8")
            self.assertEqual([item.name for item in load_workflows(root, ignore=["nightly.yaml"])], ["CI"])
            self.assertEqual(
                [item.name for item in load_workflows(root, ignore=[".github/workflows/ci.yml"])],
                ["Nightly"],
            )

    def test_missing_workflow_directory_returns_empty(self) -> None:
        with temp_dir() as root:
            self.assertEqual(load_workflows(root), [])


if __name__ == "__main__":
    unittest.main()
