"""Load and normalize GitHub Actions workflow files."""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any

import yaml

from .models import Job, Step, Workflow


def _normalize_events(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, str):
        return {value: None}
    if isinstance(value, list):
        return {str(item): None for item in value}
    if isinstance(value, dict):
        return {str(key): event for key, event in value.items()}
    return {"<invalid>": value}


def _normalize_runs_on(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, dict):
        labels = value.get("labels")
        if isinstance(labels, str):
            return [labels]
        if isinstance(labels, list):
            return [str(item) for item in labels]
        group = value.get("group")
        if group:
            return [f"group:{group}"]
    return []


def _as_mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def parse_workflow_text(text: str, path: str) -> Workflow:
    """Parse workflow YAML text into a normalized :class:`Workflow`."""

    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return Workflow(
            path=path,
            name=Path(path).name,
            parse_error=f"YAML parse error: {exc}",
        )

    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        return Workflow(
            path=path,
            name=Path(path).name,
            parse_error="Workflow must be a YAML mapping at the top level.",
        )

    # PyYAML follows YAML 1.1 and parses an unquoted ``on`` key as boolean True.
    if True in raw and "on" not in raw:
        raw["on"] = raw.pop(True)

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        name = Path(path).name

    concurrency_raw = raw.get("concurrency")
    if isinstance(concurrency_raw, str):
        concurrency: dict[str, Any] | None = {"group": concurrency_raw}
    elif isinstance(concurrency_raw, dict):
        concurrency = concurrency_raw
    else:
        concurrency = None

    jobs: dict[str, Job] = {}
    raw_jobs = _as_mapping(raw.get("jobs"))
    for job_id, job_value in raw_jobs.items():
        job_data = _as_mapping(job_value)
        steps: list[Step] = []
        raw_steps = job_data.get("steps")
        if isinstance(raw_steps, list):
            for index, step_value in enumerate(raw_steps):
                step_data = _as_mapping(step_value)
                steps.append(
                    Step(
                        index=index,
                        name=step_data.get("name") if isinstance(step_data.get("name"), str) else None,
                        uses=step_data.get("uses") if isinstance(step_data.get("uses"), str) else None,
                        run=step_data.get("run") if isinstance(step_data.get("run"), str) else None,
                        with_=_as_mapping(step_data.get("with")),
                        if_condition=(
                            step_data.get("if") if isinstance(step_data.get("if"), str) else None
                        ),
                        env=_as_mapping(step_data.get("env")),
                        continue_on_error=step_data.get("continue-on-error", False),
                        raw=step_data,
                    )
                )

        timeout = job_data.get("timeout-minutes")
        timeout_minutes = timeout if isinstance(timeout, int) and not isinstance(timeout, bool) else None
        strategy = _as_mapping(job_data.get("strategy"))
        jobs[str(job_id)] = Job(
            id=str(job_id),
            name=job_data.get("name") if isinstance(job_data.get("name"), str) else None,
            runs_on=_normalize_runs_on(job_data.get("runs-on")),
            timeout_minutes=timeout_minutes,
            steps=steps,
            strategy=strategy,
            needs=_as_list(job_data.get("needs")),
            if_condition=job_data.get("if") if isinstance(job_data.get("if"), str) else None,
            permissions=job_data.get("permissions"),
            uses=job_data.get("uses") if isinstance(job_data.get("uses"), str) else None,
            with_=_as_mapping(job_data.get("with")),
            env=_as_mapping(job_data.get("env")),
            raw=job_data,
        )

    return Workflow(
        path=path,
        name=name.strip(),
        events=_normalize_events(raw.get("on")),
        permissions=raw.get("permissions"),
        concurrency=concurrency,
        env=_as_mapping(raw.get("env")),
        jobs=jobs,
        raw=raw,
    )


def _is_ignored(relative_path: str, patterns: list[str]) -> bool:
    basename = Path(relative_path).name
    for pattern in patterns:
        normalized = pattern.strip().replace("\\", "/")
        if not normalized:
            continue
        if fnmatch.fnmatch(relative_path, normalized) or fnmatch.fnmatch(basename, normalized):
            return True
    return False


def load_workflows(root: Path, ignore: list[str] | None = None) -> list[Workflow]:
    """Load ``.github/workflows/*.yml`` and ``*.yaml`` from ``root``."""

    workflows_dir = root / ".github" / "workflows"
    if not workflows_dir.is_dir():
        return []

    patterns = ignore or []
    workflows: list[Workflow] = []
    candidates = sorted(
        path for path in workflows_dir.iterdir() if path.is_file() and path.suffix.lower() in {".yml", ".yaml"}
    )
    for path in candidates:
        relative = path.relative_to(root).as_posix()
        if _is_ignored(relative, patterns):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            workflows.append(
                Workflow(path=relative, name=path.name, parse_error=f"Could not read workflow: {exc}")
            )
            continue
        workflows.append(parse_workflow_text(text, relative))
    return workflows
