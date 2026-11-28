import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


def hello_world_plan_msg() -> str:
    start = RUN_SH.index("PLAN_MSG=\"Read data/task.json. Write data/steps.md containing only 6 to 10")
    return RUN_SH[start:RUN_SH.index("\n", start)]


def app_gate_branch() -> str:
    start = RUN_SH.index("G1_install_app|G3_web_bundle|G6_app_tests)")
    return RUN_SH[start:RUN_SH.index("esac", start)]


class ExpoVersionPinTest(unittest.TestCase):
    def test_hello_world_planner_does_not_look_up_latest_expo(self):
        self.assertNotIn("npm view expo version", hello_world_plan_msg())

    def test_hello_world_planner_keeps_the_version_pinned_by_the_template(self):
        self.assertIn("already pinned in package.json", hello_world_plan_msg())

    def test_expo_version_for_repairs_comes_from_the_template_for_expo_default(self):
        # the dependency repair writes "^" + EXPO_VER; for the template that must be the version package.json pins
        self.assertIn('json.load(open("package.json"))["dependencies"]["expo"]', RUN_SH)

    def test_app_gate_prompt_keeps_the_template_expo_version(self):
        self.assertIn("already in package.json", app_gate_branch())
        self.assertIn("do not upgrade expo", app_gate_branch())


if __name__ == "__main__":
    unittest.main()
