import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import check_plan

GOOD = "# Plan\n## Files\n- todo_store.py\n## Steps\n1. write\n## Tests\n- test_todo_store.py\n" + ("Real detail line about the work.\n" * 50)

class CheckPlanTests(unittest.TestCase):
    def test_complete_plan_passes(self):
        self.assertEqual(check_plan.missing(GOOD, ["todo_store.py", "test_todo_store.py"]), [])

    def test_missing_section_fails(self):
        self.assertIn("missing section: ## Tests", check_plan.missing(GOOD.replace("## Tests", "## Other"), []))

    def test_missing_required_file_fails(self):
        self.assertIn("missing file: utils.py", check_plan.missing(GOOD, ["utils.py"]))

    def test_placeholder_plan_fails(self):
        junk = "# Build Plan\n## Files to Create\n1. file1.ext\n2. ...\n"
        problems = check_plan.missing(junk, ["package.json"])
        self.assertTrue(any("placeholder" in p for p in problems))
        self.assertTrue(any("too short" in p for p in problems))
        self.assertIn("missing file: package.json", problems)

    def test_global_install_is_rejected(self):
        plan = GOOD + "1. Run npm install -g expo-cli\n"
        self.assertTrue(any("banned command" in p for p in check_plan.missing(plan, [])))

if __name__ == "__main__":
    unittest.main()
