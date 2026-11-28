import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import plan_template  # noqa: E402

RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


class PlanFilesTest(unittest.TestCase):
    def test_hello_world_plan_names_no_server_files(self):
        text = plan_template.render({"checks": {"G1_install_app": "npm ci", "G6_app_tests": "npx jest"}})
        self.assertNotIn("server/", text)
        for f in ("package.json", "tsconfig.json", "app.json"):
            self.assertIn(f"`{f}`", text)

    def test_server_gate_plan_names_server_files(self):
        text = plan_template.render({"checks": {"G7_server_tests": "node --test"}})
        self.assertIn("`server/package.json`", text)
        self.assertIn("`server/test/e2e.sh`", text)

    def test_run_sh_plan_files_depend_on_server_gates(self):
        self.assertNotIn('PLAN_FILES="package.json tsconfig.json app.json server/package.json server/test/e2e.sh"', RUN_SH)
        self.assertIn('PLAN_FILES="package.json tsconfig.json app.json"', RUN_SH)
        self.assertIn("G7_server_tests", RUN_SH)


if __name__ == "__main__":
    unittest.main()
