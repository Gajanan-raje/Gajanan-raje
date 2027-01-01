#!/usr/bin/env python3
"""Unit tests for fail-closed behavior in scripts/fetch_contributions.py."""
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fetch_contributions as fc  # noqa: E402


class _FakeResponse:
    def __init__(self, payload):
        self._bytes = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _valid_graphql_payload():
    return {
        "data": {
            "user": {
                "repositories": {"totalCount": 16},
                "pinnedItems": {
                    "nodes": [
                        {
                            "name": "Example-Repo",
                            "description": "Real test repo",
                            "url": "https://github.com/Gajanan-raje/Example-Repo",
                            "stargazerCount": 2,
                            "primaryLanguage": {"name": "Python", "color": "#3572A5"},
                        }
                    ]
                },
                "year": {
                    "contributionCalendar": {
                        "totalContributions": 1,
                        "weeks": [
                            {"contributionDays": [{"date": "2027-01-01", "contributionCount": 1}]}
                        ],
                    }
                },
                "recent": {
                    "contributionCalendar": {
                        "weeks": [
                            {
                                "contributionDays": [
                                    {"date": "2026-12-30", "contributionCount": 2},
                                    {"date": "2026-12-31", "contributionCount": 3},
                                    {"date": "2027-01-01", "contributionCount": 1},
                                ]
                            }
                        ]
                    }
                },
            }
        }
    }


def _seed_existing_real_data(data_dir):
    c = {
        "sample": False,
        "year": 2027,
        "year_total": 1,
        "year_days": [{"date": "2027-01-01", "count": 1}],
        "recent_days": [{"date": "2027-01-01", "count": 1}],
        "months": [{"month": "Jan", "count": 1}],
        "current_streak": 1,
        "longest_streak": 1,
        "active_days": 1,
        "busiest_day": {"date": "2027-01-01", "count": 1},
    }
    r = {
        "sample": False,
        "public_repos": 16,
        "pinned": [
            {
                "name": "Preserved-Repo",
                "description": "Original real data",
                "url": "https://github.com/Gajanan-raje/Preserved-Repo",
                "stars": 0,
                "language": "Python",
                "language_color": "#3572A5",
            }
        ],
    }
    c_path = data_dir / "contributions.json"
    r_path = data_dir / "repos.json"
    c_path.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
    r_path.write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8")
    return c_path.read_text(encoding="utf-8"), r_path.read_text(encoding="utf-8")


class FetchContributionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        self.today = date(2027, 1, 1)

    def tearDown(self):
        self.tmp.cleanup()

    def test_successful_api_fetch_writes_real_data_atomically(self):
        def opener(req, timeout=30):
            return _FakeResponse(_valid_graphql_payload())

        with mock.patch("sys.stdout", new_callable=io.StringIO):
            rc = fc.run_fetch(data_dir=self.data_dir, token="dummy-token", today=self.today, opener=opener)

        self.assertEqual(rc, 0)
        c = json.loads((self.data_dir / "contributions.json").read_text(encoding="utf-8"))
        r = json.loads((self.data_dir / "repos.json").read_text(encoding="utf-8"))
        self.assertFalse(c["sample"])
        self.assertFalse(r["sample"])
        self.assertEqual(c["year_total"], 1)
        self.assertEqual(c["active_days"], 3)
        self.assertEqual(c["current_streak"], 3)
        self.assertEqual(c["longest_streak"], 3)
        self.assertEqual(c["busiest_day"], {"date": "2026-12-31", "count": 3})
        self.assertEqual(r["public_repos"], 16)
        self.assertEqual(r["pinned"][0]["name"], "Example-Repo")
        # No leftover temp files
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])

    def test_missing_token_preserves_existing_real_data(self):
        orig_c, orig_r = _seed_existing_real_data(self.data_dir)
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            rc = fc.run_fetch(data_dir=self.data_dir, token="", today=self.today)

        self.assertEqual(rc, 0)
        self.assertIn("WARNING", err.getvalue())
        self.assertEqual((self.data_dir / "contributions.json").read_text(encoding="utf-8"), orig_c)
        self.assertEqual((self.data_dir / "repos.json").read_text(encoding="utf-8"), orig_r)

    def test_network_failure_preserves_existing_real_data(self):
        orig_c, orig_r = _seed_existing_real_data(self.data_dir)

        def failing_opener(req, timeout=30):
            raise URLError("connection reset")

        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            rc = fc.run_fetch(data_dir=self.data_dir, token="dummy-token", today=self.today, opener=failing_opener)

        self.assertEqual(rc, 0)
        self.assertIn("WARNING", err.getvalue())
        self.assertEqual((self.data_dir / "contributions.json").read_text(encoding="utf-8"), orig_c)
        self.assertEqual((self.data_dir / "repos.json").read_text(encoding="utf-8"), orig_r)

    def test_invalid_api_response_preserves_existing_real_data(self):
        orig_c, orig_r = _seed_existing_real_data(self.data_dir)

        for bad_payload in [
            b"not-json{{{",
            {"errors": [{"message": "API rate limit exceeded"}]},
            {"data": {"user": {"repositories": {"totalCount": "wrong"}}}},
            {"data": {}},
        ]:
            def bad_opener(req, timeout=30, p=bad_payload):
                return _FakeResponse(p)

            err = io.StringIO()
            with mock.patch("sys.stderr", err):
                rc = fc.run_fetch(data_dir=self.data_dir, token="dummy-token", today=self.today, opener=bad_opener)

            self.assertEqual(rc, 0)
            self.assertIn("WARNING", err.getvalue())
            self.assertEqual((self.data_dir / "contributions.json").read_text(encoding="utf-8"), orig_c)
            self.assertEqual((self.data_dir / "repos.json").read_text(encoding="utf-8"), orig_r)

    def test_existing_sample_data_not_treated_as_valid_real_data(self):
        (self.data_dir / "contributions.json").write_text(json.dumps({"sample": True}), encoding="utf-8")
        (self.data_dir / "repos.json").write_text(json.dumps({"sample": True}), encoding="utf-8")
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            rc = fc.run_fetch(data_dir=self.data_dir, token="", today=self.today)

        self.assertEqual(rc, 1)
        self.assertIn("ERROR", err.getvalue())

    def test_no_existing_data_fails_explicitly_without_creating_fake_files(self):
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            rc = fc.run_fetch(data_dir=self.data_dir, token="", today=self.today)

        self.assertEqual(rc, 1)
        self.assertIn("ERROR", err.getvalue())
        self.assertFalse((self.data_dir / "contributions.json").exists())
        self.assertFalse((self.data_dir / "repos.json").exists())

    def test_atomic_write_cleans_up_temp_file_on_replace_failure(self):
        orig_c, _ = _seed_existing_real_data(self.data_dir)
        target = self.data_dir / "contributions.json"
        with mock.patch("fetch_contributions.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                fc.atomic_write_json(target, {"sample": False, "year": 2027})
        self.assertEqual(target.read_text(encoding="utf-8"), orig_c)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
