"""Static rules for GitHub Actions workflows.

Rules are intentionally conservative: each finding is a concrete, explainable
maintenance opportunity, not a generic lint complaint. Runtime rules live in
``runtime.py`` and operate on observed run data instead of YAML.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from .models import Finding, Job, Workflow, finding_sort_key

DOCS_BASE = "https://github.com/mxuende/runnerledger/blob/main/docs/rules.md"


@dataclass(frozen=True)
class RuleSpec:
    id: str
    title: str
    category: str
    weight: float
    description: str
    check: Callable[[Workflow], list[Finding]]

    @property
    def docs_url(self) -> str:
        return f"{DOCS_BASE}#{self.id.lower()}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "weight": self.weight,
            "description": self.description,
            "docs_url": self.docs_url,
        }


RULES: dict[str, RuleSpec] = {}


def rule(
    rule_id: str,
    title: str,
    category: str,
    weight: float,
    description: str,
) -> Callable[[Callable[[Workflow], list[Finding]]], Callable[[Workflow], list[Finding]]]:
    """Register a workflow check under a stable rule id."""

    def decorator(fn: Callable[[Workflow], list[Finding]]) -> Callable[[Workflow], list[Finding]]:
        RULES[rule_id] = RuleSpec(
            id=rule_id,
            title=title,
            category=category,
            weight=weight,
            description=description,
            check=fn,
        )
        return fn

    return decorator


def _finding(
    severity: str,
    workflow: Workflow,
    message: str,
    suggestion: str,
    *,
    job: str | None = None,
    step: int | None = None,
    evidence: str | None = None,
) -> Finding:
    # rule_id/title/category/weight/docs_url are filled in by run_rules().
    return Finding(
        rule_id="",
        severity=severity,
        title="",
        workflow=workflow.path,
        message=message,
        suggestion=suggestion,
        job=job,
        step=step,
        evidence=evidence,
    )


def _action_path(uses: str | None) -> str:
    if not uses:
        return ""
    return uses.split("@", 1)[0].lower()


def _is_setup_action(uses: str | None, name: str) -> bool:
    path = _action_path(uses)
    return path.endswith(f"/{name}") or path == name


def _matrix_size(strategy: dict[str, Any]) -> int:
    matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
    if not isinstance(matrix, dict):
        return 0
    size = 1
    has_axis = False
    for key, value in matrix.items():
        if key in {"include", "exclude"}:
            continue
        if isinstance(value, list):
            size *= max(1, len(value))
            has_axis = True
    if not has_axis:
        return 0
    include = matrix.get("include")
    if isinstance(include, list):
        size += len(include)
    exclude = matrix.get("exclude")
    if isinstance(exclude, list):
        size = max(1, size - len(exclude))
    return size


def _has_actions_cache(job: Job, *keywords: str) -> bool:
    for step in job.steps:
        if "actions/cache" not in _action_path(step.uses):
            continue
        haystack = " ".join(
            str(step.with_.get(key, "")) for key in ("key", "path", "restore-keys")
        ).lower()
        if any(keyword.lower() in haystack for keyword in keywords):
            return True
    return False


@rule(
    "RL000",
    "Workflow YAML is invalid",
    "correctness",
    10.0,
    "A workflow that cannot be parsed cannot be analyzed or reliably maintained. Fix the YAML first.",
)
def check_invalid_yaml(workflow: Workflow) -> list[Finding]:
    if not workflow.parse_error:
        return []
    return [
        _finding(
            "high",
            workflow,
            f"{workflow.path} could not be parsed: {workflow.parse_error}",
            "Fix the YAML syntax error and run `runnerledger scan` again.",
            evidence=workflow.parse_error,
        )
    ]


@rule(
    "RL101",
    "No concurrency group cancels superseded runs",
    "cost",
    5.0,
    "Without a concurrency group, rapid pushes and PR updates queue redundant runs that consume minutes.",
)
def check_missing_concurrency(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    if workflow.concurrency:
        return []
    events = set(workflow.events)
    if not events or events <= {"workflow_call"}:
        return []
    if not events & {"push", "pull_request", "pull_request_target", "workflow_dispatch", "schedule"}:
        return []
    return [
        _finding(
            "medium",
            workflow,
            "Workflow has no `concurrency` group, so superseded runs are not cancelled.",
            "Add a top-level `concurrency` group with `cancel-in-progress: true`.",
            evidence=f"on: {', '.join(sorted(events))}",
        )
    ]


@rule(
    "RL102",
    "Dependencies are installed without caching",
    "cost",
    4.0,
    "Setup actions and package managers can reuse dependency downloads when a cache is configured.",
)
def check_missing_dependency_cache(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        if job.uses:
            continue
        setup_cache: dict[str, bool] = {}
        for step in job.steps:
            uses = step.uses or ""
            if _is_setup_action(uses, "setup-node"):
                setup_cache["node"] = bool(step.with_.get("cache"))
            elif _is_setup_action(uses, "setup-python"):
                setup_cache["python"] = bool(step.with_.get("cache"))
            elif _is_setup_action(uses, "setup-java"):
                setup_cache["java"] = bool(step.with_.get("cache"))
            elif _is_setup_action(uses, "setup-ruby"):
                setup_cache["ruby"] = bool(step.with_.get("bundler-cache"))
            elif _is_setup_action(uses, "setup-dotnet"):
                setup_cache["dotnet"] = bool(step.with_.get("cache"))

        ecosystems = {
            "node": (
                re.compile(
                    r"\b(?:npm\s+(?:ci|install|i)\b|pnpm\s+(?:install|i)\b|"
                    r"yarn(?:\s+(?:install|--frozen-lockfile|--immutable|--silent|--non-interactive))*\b"
                    r"(?=\s*(?:$|[;&|])))",
                    re.MULTILINE,
                ),
                ("npm", "yarn", "pnpm", "node_modules"),
            ),
            "python": (
                re.compile(r"\b(?:pip3?\s+install|python(?:\d+(?:\.\d+)?)?\s+-m\s+pip\s+install|uv\s+(?:sync|pip\s+install))\b"),
                ("pip", "uv", "poetry"),
            ),
            "java": (
                re.compile(r"\b(?:\./gradlew\b|gradle\s+\w|mvn\s+\w)"),
                ("gradle", "maven", "m2", ".m2"),
            ),
            "ruby": (
                re.compile(r"\bbundle\s+install\b"),
                ("bundle", "gems", "ruby"),
            ),
            "dotnet": (
                re.compile(r"\bdotnet\s+(?:restore|build|test)\b"),
                ("nuget", "dotnet"),
            ),
        }
        for step in job.steps:
            if not step.run:
                continue
            for name, (pattern, keywords) in ecosystems.items():
                if not pattern.search(step.run):
                    continue
                if setup_cache.get(name) or _has_actions_cache(job, *keywords):
                    continue
                findings.append(
                    _finding(
                        "medium",
                        workflow,
                        f"Job '{job.id}' installs {name} dependencies without a dependency cache.",
                        "Enable `cache:` on the setup action or add `actions/cache` keyed on the lockfile.",
                        job=job.id,
                        step=step.index,
                        evidence=step.run.strip().splitlines()[0][:160],
                    )
                )
                break
            else:
                continue
            break
    return findings


@rule(
    "RL103",
    "push and pull_request triggers duplicate CI runs",
    "cost",
    2.0,
    "Running the same workflow on both push and pull_request can execute each change twice.",
)
def check_duplicate_push_pr(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    if "push" in workflow.events and "pull_request" in workflow.events:
        return [
            _finding(
                "low",
                workflow,
                "Workflow runs on both `push` and `pull_request`, which often duplicates CI for branch PRs.",
                "Restrict `push` to the default branch (for example `branches: [main]`) or remove one trigger.",
                evidence="on: push, pull_request",
            )
        ]
    return []


@rule(
    "RL104",
    "Job has no timeout-minutes",
    "reliability",
    3.0,
    "A hung job can occupy a runner for the platform default (up to 360 minutes). Set an explicit timeout.",
)
def check_missing_timeout(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        if job.uses or job.raw.get("timeout-minutes") is not None:
            continue
        findings.append(
            _finding(
                "medium",
                workflow,
                f"Job '{job.id}' has no `timeout-minutes`; a stuck step can run for hours.",
                "Add `timeout-minutes` sized to the job's normal p95 duration plus headroom.",
                job=job.id,
                evidence=f"runs-on: {', '.join(job.runs_on) or '<unset>'}",
            )
        )
    return findings


_MUTABLE_REF = re.compile(r"^[vV]?\d+(?:\.\d+)*$|^(?:main|master|HEAD|latest)$")


@rule(
    "RL105",
    "Action reference is not pinned to a commit SHA",
    "security",
    1.0,
    "Tags and branches are mutable. Pinning third-party actions to a full commit SHA makes builds reproducible.",
)
def check_mutable_action_refs(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        for step in job.steps:
            uses = step.uses
            if not uses or uses.startswith("./") or uses.startswith("docker://"):
                continue
            if "@" not in uses:
                findings.append(
                    _finding(
                        "medium",
                        workflow,
                        f"Action '{uses}' has no version or commit ref.",
                        "Pin the action to a full 40-character commit SHA and update it deliberately.",
                        job=job.id,
                        step=step.index,
                        evidence=uses,
                    )
                )
                continue
            action, ref = uses.rsplit("@", 1)
            if re.fullmatch(r"[0-9a-fA-F]{40}", ref):
                continue
            findings.append(
                _finding(
                    "low",
                    workflow,
                    f"Action '{action}@{ref}' uses a mutable ref instead of a full commit SHA.",
                    "Pin to a 40-character commit SHA (Dependabot can keep the pin updated).",
                    job=job.id,
                    step=step.index,
                    evidence=uses,
                )
            )
    return findings


@rule(
    "RL106",
    "Large build matrix",
    "cost",
    2.0,
    "Every matrix cell is a separate job. Large matrices multiply runner minutes and failure fan-out.",
)
def check_large_matrix(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        size = _matrix_size(job.strategy)
        if size > 12:
            findings.append(
                _finding(
                    "medium",
                    workflow,
                    f"Job '{job.id}' expands to as many as {size} matrix jobs.",
                    "Move the full matrix to a scheduled workflow or trim OS/runtime combinations on pull requests.",
                    job=job.id,
                    evidence=f"estimated matrix size: {size}",
                )
            )
    return findings


@rule(
    "RL107",
    "Job uses a higher-cost runner class",
    "cost",
    1.0,
    "macOS minutes are billed at 10x and Windows minutes at 2x the Linux rate on standard GitHub-hosted runners.",
)
def check_expensive_runners(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        labels = " ".join(job.runs_on).lower()
        if "self-hosted" in labels:
            continue
        if "macos" in labels:
            findings.append(
                _finding(
                    "low",
                    workflow,
                    f"Job '{job.id}' runs on macOS, billed at 10x the Linux per-minute rate.",
                    "Run macOS-only steps on macOS and move portable checks to ubuntu-latest.",
                    job=job.id,
                    evidence=f"runs-on: {', '.join(job.runs_on)}",
                )
            )
        elif "windows" in labels:
            findings.append(
                _finding(
                    "info",
                    workflow,
                    f"Job '{job.id}' runs on Windows, billed at 2x the Linux per-minute rate.",
                    "Keep Windows coverage for platform-specific tests and move portable checks to ubuntu-latest.",
                    job=job.id,
                    evidence=f"runs-on: {', '.join(job.runs_on)}",
                )
            )
    return findings


@rule(
    "RL108",
    "Cache key is not tied to a lockfile",
    "reliability",
    2.0,
    "A cache key without hashFiles() either never invalidates or is shared across incompatible dependency versions.",
)
def check_cache_key(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        for step in job.steps:
            if "actions/cache" not in _action_path(step.uses):
                continue
            key = step.with_.get("key")
            if not key:
                findings.append(
                    _finding(
                        "medium",
                        workflow,
                        f"Cache step in job '{job.id}' has no `key`.",
                        "Set `key` with a lockfile hash, for example `${{ runner.os }}-deps-${{ hashFiles('**/package-lock.json') }}`.",
                        job=job.id,
                        step=step.index,
                        evidence="actions/cache without key",
                    )
                )
            elif "hashFiles(" not in str(key):
                findings.append(
                    _finding(
                        "low",
                        workflow,
                        f"Cache key '{key}' in job '{job.id}' is not tied to a lockfile hash.",
                        "Include `hashFiles()` in the key so dependency changes invalidate the cache.",
                        job=job.id,
                        step=step.index,
                        evidence=str(key),
                    )
                )
    return findings


@rule(
    "RL109",
    "Artifact retention is unbounded",
    "cost",
    0.5,
    "Uploaded artifacts count against repository storage until they expire. Set a short retention for ephemeral outputs.",
)
def check_artifact_retention(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        for step in job.steps:
            if "actions/upload-artifact" not in _action_path(step.uses):
                continue
            retention = step.with_.get("retention-days")
            if retention is None:
                findings.append(
                    _finding(
                        "low",
                        workflow,
                        f"Artifact upload in job '{job.id}' does not set `retention-days`.",
                        "Set `retention-days: 7` (or the shortest period that supports debugging).",
                        job=job.id,
                        step=step.index,
                        evidence=step.uses or "actions/upload-artifact",
                    )
                )
            elif isinstance(retention, int) and not isinstance(retention, bool) and retention > 14:
                findings.append(
                    _finding(
                        "info",
                        workflow,
                        f"Artifact upload in job '{job.id}' keeps artifacts for {retention} days.",
                        "Use 7-14 days for test artifacts; keep release artifacts as GitHub Releases instead.",
                        job=job.id,
                        step=step.index,
                        evidence=f"retention-days: {retention}",
                    )
                )
    return findings


@rule(
    "RL110",
    "Workflow permissions are not explicit",
    "security",
    3.0,
    "Explicit least-privilege permissions reduce the impact of a compromised action or script.",
)
def check_missing_permissions(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error or not workflow.jobs:
        return []
    if workflow.permissions is not None:
        return []
    for job in workflow.jobs.values():
        if job.permissions is not None:
            continue
        return [
            _finding(
                "medium",
                workflow,
                "Workflow does not declare explicit `permissions`; the token may have broader access than needed.",
                "Add top-level `permissions: contents: read` and grant write scopes only to the jobs that need them.",
                job=job.id,
                evidence="permissions: <unset>",
            )
        ]
    return []


@rule(
    "RL111",
    "pull_request_target executes or checks out PR-controlled code",
    "security",
    6.0,
    "pull_request_target runs with the base repository token and secrets. Checking out the PR head there is dangerous.",
)
def check_pull_request_target_risk(workflow: Workflow) -> list[Finding]:
    if workflow.parse_error or "pull_request_target" not in workflow.events:
        return []
    findings: list[Finding] = []
    for job in workflow.jobs.values():
        for step in job.steps:
            env: dict[str, Any] = {}
            for mapping in (workflow.env, job.env, step.env):
                if isinstance(mapping, dict):
                    env.update({str(key): value for key, value in mapping.items()})
            step_text = " ".join(
                [
                    step.uses or "",
                    step.run or "",
                    " ".join(f"{key}={value}" for key, value in step.with_.items()),
                ]
            )

            def expand(value: Any, depth: int = 0, seen: frozenset[str] = frozenset()) -> str:
                text = str(value)
                if depth > 8:
                    return text

                def repl(match: re.Match[str]) -> str:
                    name = match.group(1)
                    if name in seen or name not in env:
                        return match.group(0)
                    return expand(env[name], depth + 1, seen | {name})

                return re.sub(r"\$\{\{\s*env\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}", repl, text)

            values = [
                expand(step.uses or ""),
                expand(step.run or ""),
                " ".join(expand(f"{key}={value}") for key, value in step.with_.items()),
            ]
            # Step-scoped env values are directly exposed to the step. Workflow
            # and job env values are included when their names occur in the step.
            for name, value in env.items():
                if name in step.env or name in step_text:
                    values.append(expand(value))
            haystack = " ".join(values)
            checks_out_head = (
                "actions/checkout" in _action_path(step.uses)
                and "pull_request.head" in str(step.with_.get("ref", ""))
            )
            runs_pr_code = bool(
                re.search(r"github\.event\.pull_request\.head|github\.head_ref|refs/pull/", haystack)
            )
            if checks_out_head or runs_pr_code:
                findings.append(
                    _finding(
                        "critical",
                        workflow,
                        "pull_request_target workflow checks out or executes code from the pull request head.",
                        "Use `pull_request` for PR code, or isolate untrusted work in a separate workflow with read-only permissions and no secrets.",
                        job=job.id,
                        step=step.index,
                        evidence=(step.uses or step.run or "pull request head reference").strip().splitlines()[0][:160],
                    )
                )
    return findings


def run_rules(workflows: list[Workflow], ignore_rules: list[str] | None = None) -> list[Finding]:
    """Run every registered static rule and return sorted findings."""

    ignored = set(ignore_rules or [])
    findings: list[Finding] = []
    for spec in RULES.values():
        if spec.id in ignored:
            continue
        for workflow in workflows:
            for finding in spec.check(workflow):
                finding.rule_id = spec.id
                finding.title = spec.title
                finding.category = spec.category
                finding.weight = spec.weight
                finding.docs_url = spec.docs_url
                findings.append(finding)
    return sorted(findings, key=finding_sort_key)


def rule_catalog() -> list[dict[str, Any]]:
    """Return the rule catalog as serializable dictionaries."""

    return [spec.to_dict() for spec in RULES.values()]
