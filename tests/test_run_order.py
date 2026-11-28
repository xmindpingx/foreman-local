import unittest
from pathlib import Path

RUN_SH = (Path(__file__).resolve().parent.parent / "scripts" / "run.sh").read_text(encoding="utf-8")


class RunOrderTest(unittest.TestCase):
    def test_scaffold_runs_before_the_architect_plans(self):
        self.assertLess(RUN_SH.index("create-expo-app@latest"), RUN_SH.index("# Phase 1: the architect"))

    def test_hello_world_plan_prompt_has_no_server_steps(self):
        self.assertIn("has_server_gates", RUN_SH)
        self.assertIn("6 to 10 numbered build steps for a hello-world Expo app", RUN_SH)
        self.assertIn("No login, no registration, no database, no server", RUN_SH)


if __name__ == "__main__":
    unittest.main()
