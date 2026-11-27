import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("evidence", ROOT / "scripts" / "evidence.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
CFG = {"window_days": 30, "high_min_verdicts": 3, "high_min_tasks": 2, "models": ["FM_coder"]}
NOW = 1_800_000_000.0
DAY = 86400


def v(task, verdict="PASS", age=1, model="FM_coder"):
    return {"ts": NOW - age * DAY, "kind": "verdict", "model": model, "task": task, "verdict": verdict}


class ConfidenceTests(unittest.TestCase):
    def test_no_evidence_is_none(self):
        c = ev.confidence([], "FM_coder", CFG, NOW)
        self.assertEqual(c["level"], "none")
        self.assertEqual(c["options"], ["benchmark", "training_plan"])

    def test_benchmark_only_is_low(self):
        rows = [{"ts": NOW, "kind": "benchmark", "model": "FM_coder"}]
        self.assertEqual(ev.confidence(rows, "FM_coder", CFG, NOW)["level"], "low")

    def test_one_pass_is_medium(self):
        self.assertEqual(ev.confidence([v("a")], "FM_coder", CFG, NOW)["level"], "medium")

    def test_high_needs_verdicts_and_tasks(self):
        rows = [v("a"), v("a"), v("b")]
        self.assertEqual(ev.confidence(rows, "FM_coder", CFG, NOW)["level"], "high")
        self.assertEqual(ev.confidence([v("a"), v("a"), v("a")], "FM_coder", CFG, NOW)["level"], "medium")

    def test_old_verdicts_fall_outside_window(self):
        rows = [v("a", age=40), v("b", age=40), v("c", age=40)]
        self.assertEqual(ev.confidence(rows, "FM_coder", CFG, NOW)["level"], "none")

    def test_fail_does_not_raise_level(self):
        rows = [v("a", verdict="FAIL"), v("b", verdict="FAIL")]
        self.assertEqual(ev.confidence(rows, "FM_coder", CFG, NOW)["level"], "low")

    def test_tuning_and_training_shown_not_counted(self):
        rows = [{"ts": NOW, "kind": "training", "model": "FM_coder", "text": "x"}]
        c = ev.confidence(rows, "FM_coder", CFG, NOW)
        self.assertEqual((c["level"], c["training_notes"]), ("none", 1))

    def test_other_models_ignored(self):
        self.assertEqual(ev.confidence([v("a", model="FM_VISION")], "FM_coder", CFG, NOW)["level"], "none")


if __name__ == "__main__":
    unittest.main()
