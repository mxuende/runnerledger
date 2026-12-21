from __future__ import annotations

import io
import json
import unittest
import urllib.error
from unittest import mock

from runnerledger.github import GitHubClient, GitHubError, parse_repo
from tests.helpers import temp_dir


class ParseRepoTests(unittest.TestCase):
    def test_variants(self):
        for value in (
            "mxuende/runnerledger",
            "https://github.com/mxuende/runnerledger",
            "https://github.com/mxuende/runnerledger/",
            "https://github.com/mxuende/runnerledger.git",
            "git@github.com:mxuende/runnerledger.git",
        ):
            with self.subTest(value=value):
                self.assertEqual(parse_repo(value), ("mxuende", "runnerledger"))

    def test_invalid(self):
        for value in ("", "onlyone", "a/b/c", "bad owner/repo", "owner/"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_repo(value)


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class GitHubClientTests(unittest.TestCase):
    def test_headers_include_token_only_when_present(self):
        client = GitHubClient(token="secret", cache_dir=None)
        self.assertEqual(client._headers()["Authorization"], "Bearer secret")
        self.assertNotIn("Authorization", GitHubClient(token="", cache_dir=None)._headers() if False else GitHubClient(cache_dir=None)._headers())

    def test_cache_round_trip(self):
        with temp_dir() as tmp:
            client = GitHubClient(cache_dir=tmp, cache_ttl_seconds=900)
            with mock.patch("urllib.request.urlopen", return_value=_Response({"ok": True})) as opened:
                self.assertEqual(client._get("/repos/o/r"), {"ok": True})
                self.assertEqual(client._get("/repos/o/r"), {"ok": True})
                self.assertEqual(opened.call_count, 1)
            self.assertEqual(len(list(tmp.glob("*.json"))), 1)

    def test_expired_cache_refetches(self):
        with temp_dir() as tmp:
            client = GitHubClient(cache_dir=tmp, cache_ttl_seconds=0)
            with mock.patch("urllib.request.urlopen", side_effect=[_Response({"n": 1}), _Response({"n": 2})]) as opened:
                self.assertEqual(client._get("/x"), {"n": 1})
                self.assertEqual(client._get("/x"), {"n": 2})
                self.assertEqual(opened.call_count, 2)

    def test_corrupt_cache_is_ignored(self):
        with temp_dir() as tmp:
            client = GitHubClient(cache_dir=tmp)
            path = client._cache_path(client.base_url + "/x", None)
            path.write_text("{not json", encoding="utf-8")
            with mock.patch("urllib.request.urlopen", return_value=_Response({"ok": 1})):
                self.assertEqual(client._get("/x"), {"ok": 1})

    def test_404_maps_to_github_error(self):
        client = GitHubClient(cache_dir=None)
        error = urllib.error.HTTPError("https://api.github.com/x", 404, "Not Found", {}, io.BytesIO(b'{"message":"Not Found"}'))
        with error:
            with mock.patch("urllib.request.urlopen", side_effect=error):
                with self.assertRaisesRegex(GitHubError, "404"):
                    client._get("/x")

    def test_rate_limit_maps_to_github_error(self):
        client = GitHubClient(cache_dir=None)
        headers = {"X-RateLimit-Remaining": "0"}
        error = urllib.error.HTTPError("https://api.github.com/x", 403, "Forbidden", headers, io.BytesIO(b'{"message":"rate limit"}'))
        with error:
            with mock.patch("urllib.request.urlopen", side_effect=error):
                with self.assertRaisesRegex(GitHubError, "rate limit"):
                    client._get("/x")

    def test_non_json_maps_to_github_error(self):
        class BadResponse(_Response):
            def read(self):
                return b"<html>oops</html>"

        client = GitHubClient(cache_dir=None)
        with mock.patch("urllib.request.urlopen", return_value=BadResponse(None)):
            with self.assertRaisesRegex(GitHubError, "non-JSON"):
                client._get("/x")

    def test_list_workflow_runs_pagination_and_cap(self):
        client = GitHubClient(cache_dir=None)
        pages = [
            {"workflow_runs": [{"id": i} for i in range(1, 101)]},
            {"workflow_runs": [{"id": i} for i in range(101, 151)]},
        ]
        with mock.patch.object(client, "_get", side_effect=pages) as get:
            runs = client.list_workflow_runs("o", "r", max_runs=120)
        self.assertEqual(len(runs), 120)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(runs[0]["id"], 1)

    def test_list_workflow_jobs_stops_on_short_page(self):
        client = GitHubClient(cache_dir=None)
        with mock.patch.object(client, "_get", return_value={"jobs": [{"id": 1}]}) as get:
            jobs = client.list_workflow_jobs("o", "r", 1)
        self.assertEqual(jobs, [{"id": 1}])
        self.assertEqual(get.call_count, 1)

    def test_read_only_get(self):
        client = GitHubClient(cache_dir=None)
        with mock.patch.object(client, "_get", return_value={"rate": {}}) as get:
            self.assertEqual(client.get_rate_limit(), {"rate": {}})
        get.assert_called_once_with("/rate_limit")


if __name__ == "__main__":
    unittest.main()
