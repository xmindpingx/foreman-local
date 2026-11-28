import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


def app_gate_branch() -> str:
    start = RUN_SH.index("G1_install_app|G3_web_bundle|G6_app_tests)")
    return RUN_SH[start:RUN_SH.index("esac", start)]


class ScaffoldStepTest(unittest.TestCase):
    def test_run_scaffolds_the_expo_default_template(self):
        self.assertIn("create-expo-app@latest", RUN_SH)
        self.assertIn("--template default@sdk-55", RUN_SH)

    def test_scaffold_skips_git_folder_from_template(self):
        self.assertIn("--exclude=./.git", RUN_SH)

    def test_scaffold_only_when_template_chosen_and_no_package_json(self):
        self.assertIn('"expo-default"', RUN_SH)
        self.assertIn("! -f package.json", RUN_SH)

    def test_run_sh_still_parses(self):
        r = subprocess.run(["bash", "-n", str(ROOT / "scripts" / "run.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class AppGatePromptTest(unittest.TestCase):
    def test_app_gates_have_their_own_prompt_branch(self):
        self.assertIn("G1_install_app|G3_web_bundle|G6_app_tests)", RUN_SH)

    def test_app_prompt_has_no_login_or_database_requirements(self):
        branch = app_gate_branch().lower()
        self.assertNotIn("register", branch)
        self.assertNotIn("sqlite", branch)
        self.assertNotIn("express", branch)
        self.assertIn("no login", branch)


if __name__ == "__main__":
    unittest.main()
