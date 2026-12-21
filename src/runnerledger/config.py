"""Configuration loading and validation for RunnerLedger."""

from __future__ import annotations

import math
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a configuration file is invalid."""


@dataclass
class Config:
    days: int = 30
    max_runs: int = 100
    max_workers: int = 4
    ignore_workflows: list[str] = field(default_factory=list)
    ignore_rules: list[str] = field(default_factory=list)
    rates: dict[str, float] = field(
        default_factory=lambda: {"linux": 0.008, "windows": 0.016, "macos": 0.08}
    )
    min_score: int | None = None
    cache_dir: str | None = ".runnerledger/cache"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _expect_int(value: Any, name: str, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{name} must be an integer.")
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}.")
    return value


def _expect_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{name} must be a number.")
    if not math.isfinite(value):
        raise ConfigError(f"{name} must be a finite number.")
    if value < 0:
        raise ConfigError(f"{name} must be >= 0.")
    return float(value)


def _expect_str_list(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{name} must be a list of strings.")
    return list(value)


def parse_config(data: dict[str, Any]) -> Config:
    """Build and validate a :class:`Config` from decoded TOML data."""

    config = Config()
    scan = data.get("scan", {})
    rates = data.get("rates", {})
    thresholds = data.get("thresholds", {})
    if not isinstance(scan, dict) or not isinstance(rates, dict) or not isinstance(thresholds, dict):
        raise ConfigError("Configuration sections must be tables.")

    if "days" in scan:
        config.days = _expect_int(scan["days"], "scan.days")
    if "max_runs" in scan:
        config.max_runs = _expect_int(scan["max_runs"], "scan.max_runs")
    if "max_workers" in scan:
        config.max_workers = _expect_int(scan["max_workers"], "scan.max_workers")
        if config.max_workers > 16:
            raise ConfigError("scan.max_workers must be <= 16.")
    if "ignore_workflows" in scan:
        config.ignore_workflows = _expect_str_list(
            scan["ignore_workflows"], "scan.ignore_workflows"
        )
    if "ignore_rules" in scan:
        config.ignore_rules = _expect_str_list(scan["ignore_rules"], "scan.ignore_rules")
    if "cache_dir" in scan:
        cache_dir = scan["cache_dir"]
        if cache_dir is not None and not isinstance(cache_dir, str):
            raise ConfigError("scan.cache_dir must be a string or null.")
        config.cache_dir = cache_dir

    for key in ("linux", "windows", "macos"):
        if key in rates:
            config.rates[key] = _expect_number(rates[key], f"rates.{key}")

    if "min_score" in thresholds:
        config.min_score = _expect_int(thresholds["min_score"], "thresholds.min_score", minimum=0)
        if config.min_score > 100:
            raise ConfigError("thresholds.min_score must be <= 100.")
    return config


def load_config(path: Path | None = None, root: Path | None = None) -> Config:
    """Load configuration from ``path`` or ``root/.runnerledger.toml``.

    A missing explicit path is an error. A missing default file returns defaults.
    """

    if path is not None:
        config_path = path
        if not config_path.is_file():
            raise ConfigError(f"Config file not found: {config_path}")
    else:
        config_path = (root or Path.cwd()) / ".runnerledger.toml"
        if not config_path.is_file():
            return Config()

    try:
        with config_path.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Could not read config {config_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("Configuration root must be a TOML table.")
    return parse_config(data)
