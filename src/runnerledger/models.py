"""Shared data models for workflows and audit findings."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SEVERITY_ORDER: dict[str, int] = {
    "info": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


@dataclass
class Step:
    """A single step inside a GitHub Actions job."""

    index: int
    name: str | None = None
    uses: str | None = None
    run: str | None = None
    with_: dict[str, Any] = field(default_factory=dict)
    if_condition: str | None = None
    env: dict[str, Any] = field(default_factory=dict)
    continue_on_error: Any = False
    raw: dict[str, Any] = field(default_factory=dict)

    def with_value(self, key: str, default: Any = None) -> Any:
        """Return a ``with`` value using a case-sensitive key."""

        return self.with_.get(key, default)


@dataclass
class Job:
    """A job in a GitHub Actions workflow."""

    id: str
    name: str | None = None
    runs_on: list[str] = field(default_factory=list)
    timeout_minutes: int | None = None
    steps: list[Step] = field(default_factory=list)
    strategy: dict[str, Any] = field(default_factory=dict)
    needs: list[str] = field(default_factory=list)
    if_condition: str | None = None
    permissions: Any = None
    uses: str | None = None
    with_: dict[str, Any] = field(default_factory=dict)
    env: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.name or self.id


@dataclass
class Workflow:
    """A parsed GitHub Actions workflow."""

    path: str
    name: str
    events: dict[str, Any] = field(default_factory=dict)
    permissions: Any = None
    concurrency: dict[str, Any] | None = None
    env: dict[str, Any] = field(default_factory=dict)
    jobs: dict[str, Job] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
    parse_error: str | None = None

    @property
    def trigger_names(self) -> list[str]:
        return sorted(self.events.keys())


@dataclass
class Finding:
    """One actionable observation produced by a rule."""

    rule_id: str
    severity: str
    title: str
    workflow: str
    message: str
    suggestion: str
    job: str | None = None
    step: int | None = None
    evidence: str | None = None
    docs_url: str | None = None
    weight: float = 0.0
    category: str = "hygiene"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def finding_sort_key(finding: Finding) -> tuple[int, str, str, str, int]:
    """Sort the most important findings first, deterministically."""

    return (
        -SEVERITY_ORDER.get(finding.severity, 0),
        finding.rule_id,
        finding.workflow,
        finding.job or "",
        finding.step if finding.step is not None else -1,
    )
