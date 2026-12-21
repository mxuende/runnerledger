"""Minimal, read-only GitHub REST client for public Actions data.

Only GET requests are made. Responses are cached on disk for a short time so
repeated local scans do not burn the unauthenticated API rate limit.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from . import __version__

API_ROOT = "https://api.github.com"
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class GitHubError(RuntimeError):
    """A readable GitHub API or network failure."""


def parse_repo(value: str) -> tuple[str, str]:
    """Parse ``owner/repo`` or a GitHub URL into ``(owner, repo)``."""

    text = value.strip()
    text = re.sub(r"^git@github\.com:", "", text)
    text = re.sub(r"^https?://(?:www\.)?github\.com/", "", text)
    text = text.rstrip("/")
    if text.endswith(".git"):
        text = text[:-4]
    parts = [part for part in text.split("/") if part]
    if len(parts) != 2:
        raise ValueError(f"Expected owner/repo or a GitHub repository URL, got: {value!r}")
    owner, repo = parts[0], parts[1]
    if owner in {".", ".."} or repo in {".", ".."}:
        raise ValueError(f"Invalid GitHub repository: {owner}/{repo}")
    if not REPO_RE.match(f"{owner}/{repo}"):
        raise ValueError(f"Invalid GitHub repository: {owner}/{repo}")
    return owner, repo


class GitHubClient:
    """Small GitHub REST client with optional on-disk response caching."""

    def __init__(
        self,
        token: str | None = None,
        *,
        timeout: float = 20.0,
        base_url: str = API_ROOT,
        cache_dir: Path | None = None,
        cache_ttl_seconds: int = 900,
    ) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        self.timeout = timeout
        self.base_url = base_url.rstrip("/")
        self.cache_dir = cache_dir
        self.cache_ttl_seconds = cache_ttl_seconds

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": f"runnerledger/{__version__}",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _cache_path(self, url: str, params: dict[str, Any] | None) -> Path | None:
        if self.cache_dir is None:
            return None
        normalized = urllib.parse.urlencode(sorted((params or {}).items()))
        digest = hashlib.sha256(f"{url}?{normalized}".encode()).hexdigest()[:24]
        return self.cache_dir / f"{digest}.json"

    def _read_cache(self, path: Path | None) -> Any | None:
        if path is None or not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        cached_at = payload.get("cached_at")
        if not isinstance(cached_at, (int, float)):
            return None
        now = time.time()
        if cached_at > now + 60 or now - cached_at > self.cache_ttl_seconds:
            return None
        return payload.get("data")

    def _write_cache(self, path: Path | None, data: Any) -> None:
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"cached_at": time.time(), "data": data}, ensure_ascii=False),
                encoding="utf-8",
            )
            tmp.replace(path)
        except OSError:
            # Caching is a convenience; a read-only cache directory must not break scans.
            return

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        cache_path = self._cache_path(f"{self.base_url}{path}", params)
        cached = self._read_cache(cache_path)
        if cached is not None:
            return cached

        request = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = ""
            code = exc.code
            reason = exc.reason
            headers = exc.headers
            try:
                parsed = json.loads(exc.read().decode("utf-8", errors="replace"))
                detail = str(parsed.get("message", ""))
            except (ValueError, OSError):
                detail = ""
            finally:
                exc.close()
            if code == 404:
                raise GitHubError(
                    f"GitHub returned 404 for {path}. Check that the repository exists and is public."
                ) from exc
            if code in {403, 429}:
                retry_after = headers.get("Retry-After") if headers else None
                remaining = headers.get("X-RateLimit-Remaining") if headers else None
                if remaining == "0" or retry_after or code == 429:
                    suffix = f" Retry after {retry_after} seconds." if retry_after else ""
                    raise GitHubError(
                        "GitHub API rate limit reached. Set GITHUB_TOKEN (a read-only token is enough) "
                        f"and try again.{suffix}"
                    ) from exc
            raise GitHubError(
                f"GitHub API error {code} for {path}: {detail or reason}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise GitHubError(f"Could not reach GitHub API: {reason}") from exc

        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            raise GitHubError(f"GitHub returned non-JSON data for {path}.") from exc
        self._write_cache(cache_path, data)
        return data

    def list_workflow_runs(
        self,
        owner: str,
        repo: str,
        *,
        days: int = 30,
        max_runs: int = 100,
    ) -> list[dict[str, Any]]:
        """Return up to ``max_runs`` workflow runs created in the last ``days`` days."""

        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
        collected: list[dict[str, Any]] = []
        per_page = 100
        page = 1
        while len(collected) < max_runs:
            payload = self._get(
                f"/repos/{owner}/{repo}/actions/runs",
                {"created": f">={since}", "per_page": per_page, "page": page},
            )
            runs = payload.get("workflow_runs", []) if isinstance(payload, dict) else []
            if not isinstance(runs, list) or not runs:
                break
            collected.extend(run for run in runs if isinstance(run, dict))
            if len(runs) < per_page:
                break
            page += 1
            if page > 10:  # 1,000 runs is plenty for a local audit.
                break
        return collected[:max_runs]

    def list_workflow_jobs(
        self, owner: str, repo: str, run_id: int, *, max_jobs: int = 200
    ) -> list[dict[str, Any]]:
        """Return jobs for a workflow run, including matrix children."""

        collected: list[dict[str, Any]] = []
        per_page = 100
        page = 1
        while len(collected) < max_jobs:
            payload = self._get(
                f"/repos/{owner}/{repo}/actions/runs/{run_id}/jobs",
                {"per_page": per_page, "page": page},
            )
            jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
            if not isinstance(jobs, list) or not jobs:
                break
            collected.extend(job for job in jobs if isinstance(job, dict))
            if len(jobs) < per_page:
                break
            page += 1
            if page > 5:
                break
        return collected[:max_jobs]

    def get_rate_limit(self) -> dict[str, Any]:
        """Return the current core rate limit (useful for diagnostics)."""

        data = self._get("/rate_limit")
        return data if isinstance(data, dict) else {}
