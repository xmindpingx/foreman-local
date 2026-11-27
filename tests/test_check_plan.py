import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import check_plan

GOOD = "# Plan\n## Files\n- todo_store.py\n## Steps\n1. write\n## Tests\n- test_todo_store.py\n"

class CheckPlanTests(unittest.TestCase):
    def test_complete_plan_passes(self):
        self.assertEqual(check_plan.missing(GOOD, ["todo_store.py", "test_todo_store.py"]), [])

    def test_missing_section_fails(self):
        self.assertIn("missing section: ## Tests", check_plan.missing(GOOD.replace("## Tests", "## Other"), []))

    def test_missing_required_file_fails(self):
        self.assertIn("missing file: utils.py", check_plan.missing(GOOD, ["utils.py"]))

if __name__ == "__main__":
    unittest.main()
