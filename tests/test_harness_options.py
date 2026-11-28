import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import serve_web

DEFAULTS = {"harness_fallback": False, "decision_log": True, "search_fallback_starter": False}


class HarnessOptionsTest(unittest.TestCase):
    def test_defaults_turn_fallback_and_search_off_and_decision_log_on(self):
        self.assertEqual(serve_web.harness_options({}), DEFAULTS)

    def test_explicit_values_are_kept(self):
        got = serve_web.harness_options({"harness_fallback": True, "decision_log": False, "search_fallback_starter": True})
        self.assertEqual(got, {"harness_fallback": True, "decision_log": False, "search_fallback_starter": True})

    def test_values_are_coerced_to_bool(self):
        got = serve_web.harness_options({"harness_fallback": "", "decision_log": 1, "search_fallback_starter": "yes"})
        self.assertEqual(got, {"harness_fallback": False, "decision_log": True, "search_fallback_starter": True})


class HarnessOptionsPageTest(unittest.TestCase):
    def test_wizard_has_checkboxes_for_each_option(self):
        html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text(encoding="utf-8")
        for box in ("f-fallback", "f-decisionlog", "f-search-fallback"):
            self.assertIn(f'id="{box}"', html)

    def test_switches_are_hidden_until_a_run_succeeds(self):
        html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text(encoding="utf-8")
        for box in ("f-fallback", "f-decisionlog", "f-search-fallback"):
            line = next(l for l in html.splitlines() if f'id="{box}"' in l)
            self.assertIn("hidden", line, box)

    def test_template_is_the_first_field_of_task_basics(self):
        html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index('id="f-boilerplate"'), html.index('id="f-slug"'))
        self.assertNotIn('value="rnr-starter"', html)

    def test_app_defaults_to_expo_template(self):
        js = (Path(__file__).resolve().parent.parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"expo-default"', js)

    def test_app_sends_each_option(self):
        js = (Path(__file__).resolve().parent.parent / "web" / "app.js").read_text(encoding="utf-8")
        for box in ("f-fallback", "f-decisionlog", "f-search-fallback"):
            self.assertIn(f'"{box}"', js)


if __name__ == "__main__":
    unittest.main()
