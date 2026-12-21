"""Tests for each static rule and the rule runner."""

from __future__ import annotations

import unittest

from runnerledger.rules import RULES, rule_catalog, run_rules

from tests.helpers import CLEAN_WORKFLOW, SHA, workflow


def check(rule_id: str, text: str):
    return RULES[rule_id].check(workflow(text))


class CleanWorkflowTests(unittest.TestCase):
    def test_clean_workflow_has_no_findings(self) -> None:
        self.assertEqual(run_rules([workflow(CLEAN_WORKFLOW)]), [])

    def test_rule_catalog_contains_all_ids(self) -> None:
        catalog = rule_catalog()
        ids = [item["id"] for item in catalog]
        self.assertEqual(len(ids), 12)
        self.assertIn("RL111", ids)
        self.assertIn("RT201", {f"RT{number}" for number in range(201, 207)})
        self.assertTrue(all(item["docs_url"].endswith(item["id"].lower()) for item in catalog))


class StaticRuleTests(unittest.TestCase):
    def test_rl000_invalid_yaml(self) -> None:
        findings = check("RL000", "name: [unclosed\n")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "high")

    def test_rl101_missing_concurrency(self) -> None:
        text = "on: [push]\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"
        findings = check("RL101", text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "medium")
        self.assertEqual(check("RL101", CLEAN_WORKFLOW), [])

    def test_rl101_skips_reusable_only_workflows(self) -> None:
        text = "on: workflow_call\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps: []\n"
        self.assertEqual(check("RL101", text), [])

    def test_rl102_uncached_npm_install(self) -> None:
        text = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-node@v4
      - run: npm ci
"""
        findings = check("RL102", text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].job, "build")
        self.assertIn("node", findings[0].message)

    def test_rl102_setup_cache_silences(self) -> None:
        text = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: npm
      - run: npm ci
"""
        self.assertEqual(check("RL102", text), [])

    def test_rl102_actions_cache_silences(self) -> None:
        text = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/cache@v4
        with:
          path: ~/.npm
          key: npm-${{ hashFiles('**/package-lock.json') }}
      - run: npm ci
"""
        self.assertEqual(check("RL102", text), [])

    def test_rl102_does_not_flag_yarn_test_or_build(self) -> None:
        for script in ("yarn test", "yarn build", "yarn lint"):
            with self.subTest(script=script):
                text = (
                    "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - uses: actions/setup-node@v4\n        with:\n          node-version: 22\n"
                    f"      - run: {script}\n"
                )
                self.assertEqual(check("RL102", text), [])
        for script in ("yarn", "yarn install", "yarn --frozen-lockfile"):
            with self.subTest(script=script):
                text = (
                    "on: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
                    "      - uses: actions/setup-node@v4\n        with:\n          node-version: 22\n"
                    f"      - run: {script}\n"
                )
                self.assertEqual(len(check("RL102", text)), 1)

    def test_rl103_duplicate_push_and_pull_request(self) -> None:
        findings = check("RL103", "on: [push, pull_request]\njobs: {}\n")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "low")
        self.assertEqual(check("RL103", "on: [push]\njobs: {}\n"), [])

    def test_rl104_missing_timeout(self) -> None:
        text = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"
        findings = check("RL104", text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].job, "a")
        self.assertEqual(check("RL104", CLEAN_WORKFLOW), [])

    def test_rl104_skips_reusable_jobs(self) -> None:
        text = "on: push\njobs:\n  reuse:\n    uses: org/repo/.github/workflows/ci.yml@main\n"
        self.assertEqual(check("RL104", text), [])

    def test_rl104_expression_timeout_counts_as_set(self) -> None:
        text = (
            "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n"
            "    timeout-minutes: ${{ fromJSON(needs.plan.outputs.timeout) }}\n"
            "    steps:\n      - run: echo hi\n"
        )
        self.assertEqual(check("RL104", text), [])

    def test_rl105_mutable_and_missing_refs(self) -> None:
        mutable = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
        findings = check("RL105", mutable)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "low")
        missing = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout\n"
        self.assertEqual(check("RL105", missing)[0].severity, "medium")
        pinned = f"on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@{SHA}\n"
        self.assertEqual(check("RL105", pinned), [])
        local = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: ./local\n      - uses: docker://alpine:3\n"
        self.assertEqual(check("RL105", local), [])

    def test_rl105_any_non_sha_ref_is_mutable(self) -> None:
        for ref in ("release-v4", "feature/x", "1.2.3-rc1", "refs/tags/v4"):
            with self.subTest(ref=ref):
                text = (
                    "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n"
                    f"      - uses: actions/checkout@{ref}\n"
                )
                findings = check("RL105", text)
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0].severity, "low")

    def test_rl106_large_matrix(self) -> None:
        text = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        node: [18, 20, 22, 24, 25]
    steps:
      - run: echo hi
"""
        findings = check("RL106", text)
        self.assertEqual(len(findings), 1)
        self.assertIn("15", findings[0].message)
        small = text.replace("[18, 20, 22, 24, 25]", "[20, 22]")
        self.assertEqual(check("RL106", small), [])

    def test_rl107_expensive_runners(self) -> None:
        macos = "on: push\njobs:\n  a:\n    runs-on: macos-latest\n    steps: []\n"
        self.assertEqual(check("RL107", macos)[0].severity, "low")
        windows = "on: push\njobs:\n  a:\n    runs-on: windows-latest\n    steps: []\n"
        self.assertEqual(check("RL107", windows)[0].severity, "info")
        self.assertEqual(check("RL107", CLEAN_WORKFLOW), [])

    def test_rl107_skips_self_hosted_runner_labels(self) -> None:
        text = (
            "on: push\njobs:\n  a:\n    runs-on: [self-hosted, macos]\n"
            "    steps:\n      - run: echo hi\n"
        )
        self.assertEqual(check("RL107", text), [])

    def test_rl108_cache_key_checks(self) -> None:
        missing = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/cache@v4\n"
        self.assertEqual(check("RL108", missing)[0].severity, "medium")
        loose = """\
on: push
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/cache@v4
        with:
          key: deps-v1
"""
        self.assertEqual(check("RL108", loose)[0].severity, "low")
        good = """\
on: push
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/cache@v4
        with:
          key: deps-${{ hashFiles('**/package-lock.json') }}
"""
        self.assertEqual(check("RL108", good), [])

    def test_rl109_artifact_retention(self) -> None:
        missing = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/upload-artifact@v4\n"
        self.assertEqual(check("RL109", missing)[0].severity, "low")
        long_retention = """\
on: push
jobs:
  a:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/upload-artifact@v4
        with:
          retention-days: 30
"""
        self.assertEqual(check("RL109", long_retention)[0].severity, "info")
        good = long_retention.replace("30", "7")
        self.assertEqual(check("RL109", good), [])

    def test_rl110_permissions(self) -> None:
        missing = "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps: []\n"
        self.assertEqual(check("RL110", missing)[0].severity, "medium")
        job_level = "on: push\njobs:\n  a:\n    permissions:\n      contents: read\n    runs-on: ubuntu-latest\n    steps: []\n"
        self.assertEqual(check("RL110", job_level), [])

    def test_rl111_pull_request_target_checkout(self) -> None:
        text = """\
on: pull_request_target
jobs:
  pr:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
"""
        findings = check("RL111", text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "critical")

    def test_rl111_pull_request_target_runs_head_ref(self) -> None:
        text = """\
on: pull_request_target
jobs:
  pr:
    runs-on: ubuntu-latest
    steps:
      - run: echo ${{ github.head_ref }}
"""
        self.assertEqual(len(check("RL111", text)), 1)

    def test_rl111_safe_workflow_has_no_finding(self) -> None:
        text = """\
on: pull_request_target
jobs:
  label:
    runs-on: ubuntu-latest
    steps:
      - run: echo hello
"""
        self.assertEqual(check("RL111", text), [])

    def test_rl111_detects_pr_ref_through_job_env(self) -> None:
        text = """\
on: pull_request_target
jobs:
  pr:
    runs-on: ubuntu-latest
    env:
      PR_REF: ${{ github.head_ref }}
    steps:
      - run: echo "$PR_REF"
"""
        findings = check("RL111", text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "critical")

    def test_rl111_detects_pr_ref_through_workflow_env_expression(self) -> None:
        text = """\
on: pull_request_target
env:
  PR_REF: ${{ github.event.pull_request.head.ref }}
jobs:
  pr:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ env.PR_REF }}"
"""
        self.assertEqual(len(check("RL111", text)), 1)

    def test_rl111_unused_env_is_not_flagged(self) -> None:
        text = """\
on: pull_request_target
jobs:
  pr:
    runs-on: ubuntu-latest
    env:
      PR_REF: ${{ github.head_ref }}
    steps:
      - run: echo hello
"""
        self.assertEqual(check("RL111", text), [])

    def test_ignore_rules_filters_and_metadata_is_attached(self) -> None:
        text = "on: [push, pull_request]\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"
        findings = run_rules([workflow(text)])
        self.assertTrue(findings)
        self.assertTrue(all(item.rule_id and item.title and item.docs_url for item in findings))
        ignored = run_rules([workflow(text)], ignore_rules=["RL101", "RL103", "RL104", "RL110"])
        self.assertEqual(ignored, [])


if __name__ == "__main__":
    unittest.main()
