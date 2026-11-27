import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import check_plan, plan_template

TASK = {"checks": {"G1_install_app": "npm ci", "G8_e2e": "bash server/test/e2e.sh"}}

class PlanTemplateTest(unittest.TestCase):
    def test_skeleton_has_required_sections_and_gates(self):
        text = plan_template.render(TASK)
        for name in TASK["checks"]:
            self.assertIn(name, text)
        self.assertIn("## Steps", text)

    def test_steps_file_is_inserted(self):
        text = plan_template.render(TASK, "1. Create package.json.\n2. Run npm install.")
        self.assertIn("1. Create package.json.", text)
        self.assertNotIn("<!-- architect", text)

    def test_skeleton_plus_steps_passes_checker(self):
        text = plan_template.render(TASK).replace(plan_template.STEPS_MARKER, "\n".join(f"{i}. Create src/screen{i}.tsx with a real component, then run npx tsc --noEmit." for i in range(1, 9)))
        self.assertEqual(check_plan.missing(text, plan_template.FIXED_FILES), [])

if __name__ == "__main__":
    unittest.main()
