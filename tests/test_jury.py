import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import jury

class JuryTests(unittest.TestCase):
    def test_checks_read_from_build_lint_test_keys(self):
        task = {"task": "t", "build": "b", "lint": "l", "test": "t", "goal": "x"}
        self.assertEqual(jury.resolve_checks(task), {"build": "b", "lint": "l", "test": "t"})

    def test_explicit_checks_map_wins(self):
        self.assertEqual(jury.resolve_checks({"checks": {"x": "y"}, "build": "b"}), {"x": "y"})

    def test_verdict_carries_model_and_requires_all_checks(self):
        ok = {"build": {"ok": True, "output": ""}}
        bad = {"build": {"ok": True, "output": ""}, "test": {"ok": False, "output": ""}}
        self.assertEqual(jury.build_verdict({"task": "t"}, ok, "FM_coder", "ts")["verdict"], "PASS")
        self.assertEqual(jury.build_verdict({"task": "t"}, bad, "FM_coder", "ts")["verdict"], "FAIL")
        self.assertEqual(jury.build_verdict({"task": "t"}, ok, "FM_coder", "ts")["model"], "FM_coder")

    def test_empty_results_is_fail(self):
        self.assertEqual(jury.build_verdict({"task": "t"}, {}, None, "ts")["verdict"], "FAIL")

    def test_model_from_flag_or_env_never_guessed(self):
        self.assertEqual(jury.resolve_model(["--model", "FM_coder"], {}), "FM_coder")
        self.assertEqual(jury.resolve_model([], {"FM_MODEL": "FM_architect"}), "FM_architect")
        self.assertIsNone(jury.resolve_model([], {}))

if __name__ == "__main__":
    unittest.main()
