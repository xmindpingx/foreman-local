import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import addons  # noqa: E402
import feature_plan  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
SERVE = (ROOT / "scripts" / "serve_web.py").read_text(encoding="utf-8")


class WizardInputTest(unittest.TestCase):
    def test_wizard_has_a_feature_logic_box(self):
        self.assertIn('id="f-feature-logic"', HTML)
        self.assertIn("What should the app do with these features?", HTML)

    def test_the_box_is_sent_with_the_task(self):
        self.assertIn('feature_logic: val("f-feature-logic")', APP_JS)
        self.assertIn('body.get("feature_logic")', SERVE)


class BriefTest(unittest.TestCase):
    def test_brief_carries_the_users_text_and_the_three_steps(self):
        brief = addons.feature_logic_brief("Remind the cook at 9.", False)
        self.assertIn("Remind the cook at 9", brief)
        self.assertIn("decide what it needs as input", brief)
        self.assertIn("check the package docs", brief)
        self.assertIn("write the logic yourself", brief)

    def test_double_quotes_are_removed_so_the_brief_fits_the_plan_message(self):
        brief = addons.feature_logic_brief('Say "hello" to the cook.', False)
        self.assertNotIn('"', brief)

    def test_empty_text_gives_no_brief(self):
        self.assertEqual(addons.feature_logic_brief("   ", False), "")

    def test_plan_file_is_mentioned_only_when_it_exists(self):
        self.assertIn("data/feature-plan.md", addons.feature_logic_brief("x", True))
        self.assertNotIn("data/feature-plan.md", addons.feature_logic_brief("x", False))


class FeaturePlanTest(unittest.TestCase):
    def test_prompt_names_the_features_and_the_users_text(self):
        prompt = feature_plan.build_prompt("A restaurant prep list.", ["notifications", "calendar"])
        self.assertIn("notifications, calendar", prompt)
        self.assertIn("A restaurant prep list.", prompt)
        self.assertIn("npx jest", prompt)

    def test_no_text_writes_no_plan(self):
        with tempfile.TemporaryDirectory() as d:
            task = Path(d) / "task.json"
            task.write_text('{"feature_logic": "  ", "addons": []}')
            self.assertIsNone(feature_plan.write_plan(task))
            self.assertFalse((Path(d) / "feature-plan.md").exists())

    def test_missing_gemini_relay_writes_the_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            task = Path(d) / "task.json"
            task.write_text('{"feature_logic": "Remind me.", "addons": ["notifications"]}')
            original = feature_plan.ASK
            feature_plan.ASK = Path(d) / "no-such-ask-gemini"
            try:
                out = feature_plan.write_plan(task)
            finally:
                feature_plan.ASK = original
            self.assertIn("did not answer", out.read_text())


if __name__ == "__main__":
    unittest.main()
