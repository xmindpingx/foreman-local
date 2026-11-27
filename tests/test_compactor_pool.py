import unittest
from pathlib import Path
import tempfile

from compactor import pool

NOW = 1_800_000_000.0
BASE = {"id": "a", "enabled": True, "model": "m", "key_name": "K",
        "daily_requests": 2, "daily_tokens": 1000, "cooldown_minutes": 15}


class PoolTests(unittest.TestCase):
    def test_disabled_and_modelless_entries_skipped(self):
        cfg = {"models": [dict(BASE, enabled=False), dict(BASE, id="b", model=None)]}
        self.assertIsNone(pool.pick(cfg, rows=[], now=NOW, env={"K": "x"}))

    def test_missing_key_skipped(self):
        cfg = {"models": [dict(BASE)]}
        self.assertIsNone(pool.pick(cfg, rows=[], now=NOW, env={}))
        self.assertEqual(pool.pick(cfg, rows=[], now=NOW, env={"K": "x"})["id"], "a")

    def test_keyless_entry_allowed(self):
        cfg = {"models": [dict(BASE, key_name=None)]}
        self.assertIsNotNone(pool.pick(cfg, rows=[], now=NOW, env={}))

    def test_daily_request_cap(self):
        day = NOW - (NOW % 86400)
        rows = [{"ts": day + 1, "id": "a", "tokens": 1}] * 2
        cfg = {"models": [dict(BASE)]}
        self.assertIsNone(pool.pick(cfg, rows=rows, now=NOW, env={"K": "x"}))

    def test_daily_token_cap(self):
        day = NOW - (NOW % 86400)
        rows = [{"ts": day + 1, "id": "a", "tokens": 1000}]
        cfg = {"models": [dict(BASE)]}
        self.assertIsNone(pool.pick(cfg, rows=rows, now=NOW, env={"K": "x"}))

    def test_cooldown_after_failure(self):
        rows = [{"ts": NOW - 60, "id": "a", "tokens": 0, "failed": True}]
        cfg = {"models": [dict(BASE)]}
        self.assertIsNone(pool.pick(cfg, rows=rows, now=NOW, env={"K": "x"}))
        rows = [{"ts": NOW - 3600, "id": "a", "tokens": 0, "failed": True}]
        self.assertIsNotNone(pool.pick(cfg, rows=rows, now=NOW, env={"K": "x"}))

    def test_record_writes_counts_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "u.jsonl"
            pool.record("a", 12, path=path, now=NOW)
            rows = pool.read_usage(path)
            self.assertEqual(rows, [{"ts": NOW, "id": "a", "tokens": 12, "failed": False}])


if __name__ == "__main__":
    unittest.main()
