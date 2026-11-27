import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("detectors", ROOT / "scripts" / "detectors.py")
det = importlib.util.module_from_spec(spec)
spec.loader.exec_module(det)
CFG = {"repeat_line_max": 5, "repeat_min_chars": 30, "stuck_turns": 6, "lessons_per_task": 2}


class DetectorTests(unittest.TestCase):
    def test_claim_without_evidence_flagged(self):
        self.assertTrue(det.fabrication("All tests pass now.", ROOT))

    def test_claim_with_evidence_clean(self):
        self.assertEqual(det.fabrication("Ran 4 tests in 0.1s\nOK\nAll tests pass.", ROOT), [])

    def test_missing_path_flagged_existing_clean(self):
        self.assertTrue(det.fabrication("edited src/nope/missing.py", ROOT))
        self.assertEqual(det.fabrication("see scripts/detectors.py", ROOT), [])

    def test_repetition(self):
        text = "I will try the same fix again and again\n" * 6
        self.assertTrue(det.repetition(text, CFG))
        self.assertEqual(det.repetition("I will try the same fix again and again\n" * 5, CFG), [])

    def test_stuck(self):
        self.assertTrue(det.stuck([{"changed": False}] * 6, CFG))
        self.assertEqual(det.stuck([{"changed": False}] * 5 + [{"changed": True}], CFG), [])

    def test_pass_requires_no_flags(self):
        self.assertEqual(det.verdict_counts(True, []), "PASS")
        self.assertEqual(det.verdict_counts(True, ["stuck"]), "FAIL")
        self.assertEqual(det.verdict_counts(False, []), "FAIL")

    def test_lessons_round_trip(self):
        tmp = Path(tempfile.mkdtemp()) / "lessons.md"
        for i in range(3):
            det.add_lesson("todo-smoke", f"lesson {i}", tmp)
        det.add_lesson("other", "unrelated", tmp)
        self.assertEqual(len(det.lessons_for("todo-smoke", CFG, tmp)), 2)
        self.assertTrue(det.lessons_for("todo-smoke", CFG, tmp)[-1].endswith("lesson 2"))


if __name__ == "__main__":
    unittest.main()
