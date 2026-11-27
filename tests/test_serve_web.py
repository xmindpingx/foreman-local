import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import serve_web


class PhaseTest(unittest.TestCase):
    def test_stale_verdict_from_other_task_is_ignored(self):
        task = {"task": "expo-baseline", "goal": "x"}
        old = {"task": "todo-smoke", "verdict": "FAIL"}
        self.assertEqual(serve_web.phase_of(task, old)["name"], "Architect")

    def test_verdict_for_same_task_is_used(self):
        task = {"task": "expo-baseline", "goal": "x"}
        self.assertEqual(serve_web.phase_of(task, {"task": "expo-baseline", "verdict": "FAIL"})["name"], "FixLoop")
        self.assertEqual(serve_web.phase_of(task, {"task": "expo-baseline", "verdict": "PASS"})["name"], "Done")

class RunVerdictTest(unittest.TestCase):
    def test_new_run_clears_old_fail(self):
        old = {"task": "expo-baseline", "verdict": "FAIL", "run": "expo-baseline-1"}
        self.assertIsNone(serve_web.verdict_for_run(old, "expo-baseline-2"))

    def test_same_run_keeps_verdict(self):
        v = {"task": "expo-baseline", "verdict": "FAIL", "run": "expo-baseline-2"}
        self.assertEqual(serve_web.verdict_for_run(v, "expo-baseline-2"), v)

    def test_current_run_is_newest_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for n in ("expo-baseline-20261127-000001", "expo-baseline-20261127-000009", "other-20270101-000000"):
                (Path(d) / n).mkdir()
            self.assertEqual(serve_web.current_run({"task": "expo-baseline"}, Path(d)), "expo-baseline-20261127-000009")

if __name__ == "__main__":
    unittest.main()
