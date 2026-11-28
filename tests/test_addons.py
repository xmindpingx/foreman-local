import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import addons  # noqa: E402
import serve_web  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


class AddonListTest(unittest.TestCase):
    def test_the_four_add_ons_are_known(self):
        self.assertEqual(addons.ADDON_KEYS, ("dark_mode", "about_page", "contact_links", "image_gallery",
                                             "notifications", "calendar", "background_tasks",
                                             "sqlite_search", "sqlite_backup", "drizzle_orm"))

    def test_no_selection_is_empty(self):
        self.assertEqual(addons.normalize_addons(None), [])
        self.assertEqual(addons.normalize_addons([]), [])

    def test_order_is_fixed_and_duplicates_are_dropped(self):
        self.assertEqual(
            addons.normalize_addons(["image_gallery", "dark_mode", "dark_mode"]),
            ["dark_mode", "image_gallery"],
        )

    def test_unknown_add_on_is_rejected(self):
        with self.assertRaises(ValueError):
            addons.normalize_addons(["login"])


class VariationTest(unittest.TestCase):
    def test_no_add_ons_is_base(self):
        self.assertEqual(addons.variation_name([]), "base")

    def test_all_four_is_all(self):
        self.assertEqual(addons.variation_name(list(addons.ADDON_KEYS)), "all")

    def test_some_use_short_codes_in_fixed_order(self):
        self.assertEqual(addons.variation_name(["about_page", "dark_mode"]), "dark-about")


class BriefTest(unittest.TestCase):
    def test_brief_names_each_chosen_feature_and_forbids_a_backend(self):
        brief = addons.addon_brief(["dark_mode", "contact_links"]).lower()
        self.assertIn("dark mode", brief)
        self.assertIn("contact links", brief)
        self.assertIn("no login and no backend", brief)
        self.assertNotIn("about page", brief)

    def test_brief_has_no_double_quotes_so_it_can_sit_in_the_plan_message(self):
        self.assertNotIn('"', addons.addon_brief(list(addons.ADDON_KEYS)))

    def test_no_selection_gives_an_empty_brief(self):
        self.assertEqual(addons.addon_brief([]), "")

    def test_cli_prints_the_brief_from_a_task_file(self):
        with tempfile.TemporaryDirectory() as d:
            task = Path(d) / "task.json"
            task.write_text(json.dumps({"addons": ["about_page"]}))
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "addons.py"), "--brief", str(task)],
                capture_output=True, text=True, check=True,
            )
            self.assertIn("About page", out.stdout)


class WizardWiringTest(unittest.TestCase):
    def test_wizard_flow_offers_each_built_add_on(self):
        import wizard_flow
        feature = next(q for q in wizard_flow.FLOW if q["id"] == "addons")
        offered = {o["value"] for o in feature["options"]}
        self.assertEqual(offered, set(addons.ADDON_KEYS) - {"drizzle_orm"})

    def test_page_sends_the_flow_answers(self):
        self.assertIn("...flowAnswers()", APP_JS)
        self.assertNotIn('checkedValues("f-addons")', APP_JS)

    def test_provider_questions_only_show_for_their_feature(self):
        import wizard_flow
        for q in wizard_flow.FLOW:
            if q["id"].endswith("_provider"):
                self.assertEqual(q["show_if"]["id"], "addons", q["id"])
                self.assertTrue(q["show_if"]["any"], q["id"])

    def test_server_normalizes_the_request_and_rejects_unknown(self):
        self.assertEqual(serve_web.addons_from_body({"addons": ["about_page"]}), ["about_page"])
        with self.assertRaises(ValueError):
            serve_web.addons_from_body({"addons": ["login"]})

    def test_run_adds_the_brief_to_the_plan_message(self):
        self.assertIn("addons.py", RUN_SH)
        self.assertIn("--brief", RUN_SH)


if __name__ == "__main__":
    unittest.main()
