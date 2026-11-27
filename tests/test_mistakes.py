import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import mistakes

class MistakeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.ledger = os.path.join(self.dir, "m.jsonl")

    def test_record_requires_error_and_appends(self):
        from pathlib import Path
        mistakes.record({"model": "FM_coder", "tool": "read", "error": "tool not found: raed"}, ledger=Path(self.ledger), now=1.0)
        with open(self.ledger) as fh:
            row = json.loads(fh.readline())
        self.assertEqual(row["tool"], "read")
        with self.assertRaises(ValueError):
            mistakes.record({"model": "FM_coder", "tool": "read", "error": ""}, ledger=Path(self.ledger))

    def test_pending_fix_is_never_applied(self):
        data = {"fixes": []}
        mistakes.add_pending({"id": "raed", "pattern": r"tool not found: raed", "correct": "read"}, data)
        self.assertIsNone(mistakes.find_verified_fix("tool not found: raed", data))

    def test_promote_only_after_passing_rerun(self):
        data = {"fixes": []}
        mistakes.add_pending({"id": "raed", "pattern": r"tool not found: raed", "correct": "read"}, data)
        mistakes.promote("raed", True, data)
        self.assertEqual(mistakes.find_verified_fix("tool not found: raed", data)["correct"], "read")

    def test_failed_reruns_go_to_manual_after_retries(self):
        data = {"fixes": []}
        mistakes.add_pending({"id": "x", "pattern": "boom", "correct": "y"}, data)
        mistakes.promote("x", False, data)
        self.assertEqual(data["fixes"][0]["status"], "pending")
        mistakes.promote("x", False, data)
        self.assertEqual(data["fixes"][0]["status"], "manual")

    def test_duplicate_and_bad_pattern_refused(self):
        data = {"fixes": []}
        mistakes.add_pending({"id": "x", "pattern": "a", "correct": "b"}, data)
        with self.assertRaises(ValueError):
            mistakes.add_pending({"id": "x", "pattern": "a", "correct": "b"}, data)
        with self.assertRaises(Exception):
            mistakes.add_pending({"id": "y", "pattern": "(", "correct": "b"}, data)

if __name__ == "__main__":
    unittest.main()
