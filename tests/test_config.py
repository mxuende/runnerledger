from __future__ import annotations

import unittest

from runnerledger.config import Config, ConfigError, load_config, parse_config
from tests.helpers import temp_dir


class ConfigTests(unittest.TestCase):
    def test_defaults(self):
        config = parse_config({})
        self.assertEqual(config.days, 30)
        self.assertEqual(config.max_workers, 4)
        self.assertEqual(config.rates["linux"], 0.008)
        self.assertIsNone(config.min_score)
        self.assertEqual(config.cache_dir, ".runnerledger/cache")

    def test_parse_full_config(self):
        config = parse_config(
            {
                "scan": {
                    "days": 7,
                    "max_runs": 50,
                    "max_workers": 8,
                    "ignore_workflows": ["legacy-*.yml"],
                    "ignore_rules": ["RL105"],
                    "cache_dir": None,
                },
                "rates": {"linux": 0.01, "windows": 0, "macos": 0.1},
                "thresholds": {"min_score": 85},
            }
        )
        self.assertEqual((config.days, config.max_runs, config.max_workers), (7, 50, 8))
        self.assertEqual(config.ignore_workflows, ["legacy-*.yml"])
        self.assertEqual(config.ignore_rules, ["RL105"])
        self.assertIsNone(config.cache_dir)
        self.assertEqual(config.rates["windows"], 0.0)
        self.assertEqual(config.min_score, 85)

    def test_invalid_values_raise_config_error(self):
        bad_cases = [
            {"scan": {"days": 0}},
            {"scan": {"days": True}},
            {"scan": {"max_runs": "10"}},
            {"scan": {"max_workers": 17}},
            {"scan": {"ignore_rules": "RL105"}},
            {"scan": {"cache_dir": 5}},
            {"rates": {"linux": -0.1}},
            {"rates": {"windows": False}},
            {"thresholds": {"min_score": 101}},
            {"scan": []},
        ]
        for data in bad_cases:
            with self.subTest(data=data):
                with self.assertRaises(ConfigError):
                    parse_config(data)

    def test_load_missing_explicit_file_is_error(self):
        with temp_dir() as tmp:
            with self.assertRaises(ConfigError):
                load_config(tmp / "nope.toml", tmp)

    def test_load_default_returns_defaults_when_absent(self):
        with temp_dir() as tmp:
            self.assertEqual(load_config(None, tmp), Config())

    def test_load_invalid_toml_is_config_error(self):
        with temp_dir() as tmp:
            path = tmp / ".runnerledger.toml"
            path.write_text("not = [valid", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(None, tmp)

    def test_load_valid_file(self):
        with temp_dir() as tmp:
            path = tmp / "custom.toml"
            path.write_text("[thresholds]\nmin_score = 90\n", encoding="utf-8")
            config = load_config(path, tmp)
            self.assertEqual(config.min_score, 90)


if __name__ == "__main__":
    unittest.main()
