import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import serve_web


class PhaseTest(unittest.TestCase):
    def test_stale_verdict_from_other_task_is_ignored(self):
        task = {"task": "expo-baseline", "goal": "x"}
        old = {"task": "todo-smoke", "verdict": "FAIL"}
        self.assertEqual(serve_web.phase_of(task, old)["name"], "Architect")

    def test_verdict_for_same_task_is_used(self):
        task = {"task": "expo-baseline", "goal": "x"}
        self.assertEqual(serve_web.phase_of(task, {"task": "expo-baseline", "verdict": "FAIL"})["name"], "FixLoop")
        self.assertEqual(serve_web.phase_of(task, {"task": "expo-baseline", "verdict": "PASS"})["name"], "Done")

class RunVerdictTest(unittest.TestCase):
    def test_new_run_clears_old_fail(self):
        old = {"task": "expo-baseline", "verdict": "FAIL", "run": "expo-baseline-1"}
        self.assertIsNone(serve_web.verdict_for_run(old, "expo-baseline-2"))

    def test_same_run_keeps_verdict(self):
        v = {"task": "expo-baseline", "verdict": "FAIL", "run": "expo-baseline-2"}
        self.assertEqual(serve_web.verdict_for_run(v, "expo-baseline-2"), v)

    def test_current_run_is_newest_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for n in ("expo-baseline-20261127-000001", "expo-baseline-20261127-000009", "other-20270101-000000"):
                (Path(d) / n).mkdir()
            self.assertEqual(serve_web.current_run({"task": "expo-baseline"}, Path(d)), "expo-baseline-20261127-000009")

class BoilerplateTest(unittest.TestCase):
    def test_default_is_expo_default_template(self):
        self.assertEqual(serve_web.normalize_boilerplate(""), "expo-default")
        self.assertEqual(serve_web.normalize_boilerplate(None), "expo-default")

    def test_wizard_offers_the_expo_template_and_the_sqlite_starter(self):
        self.assertEqual(serve_web.BOILERPLATE_OPTIONS, ("expo-default", "expo-sqlite-starter-template"))
        self.assertEqual(serve_web.STARTERS["expo-default"]["providers"], {})

    def test_hidden_starters_stay_in_code_but_are_rejected(self):
        self.assertIn("obytes", serve_web.STARTERS)
        with self.assertRaises(ValueError):
            serve_web.normalize_boilerplate("obytes")

    def test_known_option_is_kept(self):
        self.assertEqual(serve_web.normalize_boilerplate("expo-default"), "expo-default")

    def test_unknown_option_is_rejected(self):
        with self.assertRaises(ValueError):
            serve_web.normalize_boilerplate("made-up-starter")


class WizardFieldsTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        for name in ("alpha", "beta"):
            (root / name).mkdir()
            (root / name / "SKILL.md").write_text("# x\n", encoding="utf-8")
        (root / "not-a-skill").mkdir()
        self.skills_dir = root

    def tearDown(self):
        self._tmp.cleanup()

    def test_choice_default_and_reject(self):
        self.assertEqual(serve_web.normalize_choice("", ("a", "b"), "a"), "a")
        self.assertEqual(serve_web.normalize_choice("b", ("a", "b"), "a"), "b")
        with self.assertRaises(ValueError):
            serve_web.normalize_choice("zzz", ("a", "b"), "a")

    def test_int_bounds(self):
        self.assertEqual(serve_web.normalize_int("4", 1, 5, 3), 4)
        self.assertEqual(serve_web.normalize_int(None, 1, 5, 3), 3)
        with self.assertRaises(ValueError):
            serve_web.normalize_int("9", 1, 5, 3)
        with self.assertRaises(ValueError):
            serve_web.normalize_int("x", 1, 5, 3)

    def test_list_skills_only_dirs_with_skill_md(self):
        self.assertEqual(serve_web.list_skills(self.skills_dir), ["alpha", "beta"])

    def test_skills_default_from_file_and_drop_missing(self):
        defaults = ["alpha", "gone"]
        self.assertEqual(serve_web.normalize_skills(None, ["alpha", "beta"], defaults), ["alpha"])

    def test_skills_explicit_must_exist(self):
        self.assertEqual(serve_web.normalize_skills(["beta"], ["alpha", "beta"], []), ["beta"])
        with self.assertRaises(ValueError):
            serve_web.normalize_skills(["nope"], ["alpha", "beta"], [])

    def test_gates_default_all_and_need_one(self):
        self.assertEqual(serve_web.normalize_gates(None), list(serve_web.GATE_OPTIONS))
        with self.assertRaises(ValueError):
            serve_web.normalize_gates([])
        with self.assertRaises(ValueError):
            serve_web.normalize_gates(["G99"])


class StarterProvidersTest(unittest.TestCase):
    def test_feature_specific_starters_are_hidden_until_a_run_succeeds(self):
        for sid in ("create-t3-turbo", "expo-local-first", "craft-rn", "create-expo-stack"):
            self.assertIn(sid, serve_web.STARTERS)
            self.assertNotIn(sid, serve_web.BOILERPLATE_OPTIONS)

    def test_default_providers_are_first_choice(self):
        self.assertEqual(serve_web.normalize_providers("create-expo-stack", None),
                         {"auth": "supabase", "styling": "nativewind"})

    def test_provider_choice_is_kept(self):
        got = serve_web.normalize_providers("create-expo-stack", {"auth": "firebase"})
        self.assertEqual(got["auth"], "firebase")

    def test_unknown_provider_choice_rejected(self):
        with self.assertRaises(ValueError):
            serve_web.normalize_providers("create-expo-stack", {"auth": "nope"})

    def test_unknown_provider_group_rejected(self):
        with self.assertRaises(ValueError):
            serve_web.normalize_providers("create-expo-stack", {"db": "x"})

    def test_starter_without_providers_gives_empty(self):
        self.assertEqual(serve_web.normalize_providers("craft-rn", None), {})


class IgniteObytesOptionsTest(unittest.TestCase):
    def test_ignite_navigation_choices(self):
        self.assertEqual(serve_web.STARTERS["ignite"]["providers"]["navigation"], ["react-navigation", "expo-router"])
        self.assertEqual(serve_web.normalize_providers("ignite", {"navigation": "expo-router"})["navigation"], "expo-router")

    def test_obytes_styling_forms_match_its_package_json(self):
        self.assertEqual(serve_web.STARTERS["obytes"]["providers"]["styling"], ["uniwind"])
        self.assertEqual(serve_web.STARTERS["obytes"]["providers"]["forms"], ["tanstack-form-zod"])

    def test_rnr_starter_styling_forms_match_its_package_json(self):
        self.assertEqual(serve_web.STARTERS["rnr-starter"]["providers"]["styling"], ["nativewind"])
        self.assertEqual(serve_web.STARTERS["rnr-starter"]["providers"]["forms"], ["react-hook-form-zod"])

    def test_obytes_rejects_unlisted_styling(self):
        with self.assertRaises(ValueError):
            serve_web.normalize_providers("obytes", {"styling": "custom-stylesheet"})


class AppGatesTest(unittest.TestCase):
    def test_wizard_offers_only_the_app_gates(self):
        self.assertEqual(serve_web.GATE_OPTIONS, ("G1_install_app", "G3_web_bundle", "G6_app_tests", "G9_browser_smoke"))

    def test_browser_smoke_gate_runs_after_the_web_export(self):
        got = serve_web.checks_for(["G9_browser_smoke"])
        self.assertEqual(list(got), ["G3_web_bundle", "G9_browser_smoke"])
        self.assertTrue(got["G9_browser_smoke"].endswith("gate_browser_smoke.py dist --shots shots"))
        self.assertNotIn("G7_server_tests", got)

    def test_server_gates_are_kept_but_not_offered(self):
        for g in ("G1_install_server", "G7_server_tests", "G8_e2e"):
            self.assertIn(g, serve_web.LATER_GATE_COMMANDS)
            self.assertNotIn(g, serve_web.GATE_OPTIONS)

    def test_checks_map_has_each_chosen_gate_in_wizard_order(self):
        got = serve_web.checks_for(["G6_app_tests", "G1_install_app"])
        self.assertEqual(list(got), ["G1_install_app", "G6_app_tests"])
        self.assertEqual(got["G1_install_app"], "npm ci")
        self.assertEqual(got["G6_app_tests"], "npx jest")

    def test_web_bundle_gate_command(self):
        self.assertEqual(serve_web.checks_for(["G3_web_bundle"]), {"G3_web_bundle": "npx expo export --platform web"})


if __name__ == "__main__":
    unittest.main()
