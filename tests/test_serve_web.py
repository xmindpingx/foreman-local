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


if __name__ == "__main__":
    unittest.main()
