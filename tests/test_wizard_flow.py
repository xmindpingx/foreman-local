import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import serve_web  # noqa: E402
import wizard_flow as wf  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")
SERVE_WEB = (ROOT / "scripts" / "serve_web.py").read_text(encoding="utf-8")

# One entry per researched app (docs: claude/app-research.md). Each answer set must give the needs listed.
PROFILES = {
    "Candy Crush Saga": ({"where": "server", "server_needs": ["accounts", "top_scores", "synced_progress", "live_shared"]},
                         {"runtime": "server", "needs": {"accounts", "top_scores", "synced_progress", "live_shared"}, "tier": "complex"}),
    "Duolingo Super": ({"where": "server", "server_needs": ["accounts", "synced_progress"]},
                       {"runtime": "server", "needs": {"accounts", "synced_progress"}, "tier": "simple"}),
    "Subway Surfers": ({"where": "device", "scores": "platform"},
                       {"runtime": "device", "needs": set(), "tier": "none", "scores": "platform"}),
    "Angry Birds 2": ({"where": "server", "server_needs": ["top_scores", "live_shared"]},
                      {"runtime": "server", "needs": {"top_scores", "live_shared"}, "tier": "complex"}),
    "Wordscapes": ({"where": "device"},
                   {"runtime": "device", "needs": set(), "tier": "none", "scores": "none"}),
    "Super Mario Run": ({"where": "server", "server_needs": ["accounts", "purchase_check"]},
                        {"runtime": "server", "needs": {"accounts", "purchase_check"}, "tier": "simple"}),
    "Strava": ({"where": "server", "server_needs": ["accounts", "synced_progress", "top_scores", "live_shared", "purchase_check"]},
               {"runtime": "server", "needs": {"accounts", "synced_progress", "top_scores", "live_shared", "purchase_check"}, "tier": "complex"}),
    "Lightroom mobile": ({"where": "server", "server_needs": ["accounts", "synced_progress", "purchase_check"], "server_tier": "complex"},
                         {"runtime": "server", "needs": {"accounts", "synced_progress", "purchase_check"}, "tier": "complex"}),
    "Tetris": ({"where": "server", "server_needs": ["live_shared", "purchase_check"]},
               {"runtime": "server", "needs": {"live_shared", "purchase_check"}, "tier": "complex"}),
    "Pixelmator Photo": ({"where": "device"},
                         {"runtime": "device", "needs": set(), "tier": "none", "scores": "none"}),
}


class ResearchedAppsTest(unittest.TestCase):
    def test_each_researched_app_is_reproduced(self):
        for name, (answers, expect) in PROFILES.items():
            with self.subTest(app=name):
                d = wf.derive(answers)
                self.assertEqual(d["runtime"], expect["runtime"])
                self.assertEqual(set(d["server_needs"]), expect["needs"])
                self.assertEqual(d["server_tier"], expect["tier"])
                if "scores" in expect:
                    self.assertEqual(d["scores"], expect["scores"])

    def test_ten_apps_are_covered(self):
        self.assertEqual(len(PROFILES), 10)


class DeriveTest(unittest.TestCase):
    def test_unknown_where_is_rejected(self):
        with self.assertRaises(ValueError):
            wf.derive({"where": "cloud"})

    def test_server_needs_at_least_one_job(self):
        with self.assertRaises(ValueError):
            wf.derive({"where": "server", "server_needs": []})

    def test_unknown_server_job_is_rejected(self):
        with self.assertRaises(ValueError):
            wf.derive({"where": "server", "server_needs": ["login_wall"]})

    def test_device_cannot_pick_our_server_for_scores(self):
        with self.assertRaises(ValueError):
            wf.derive({"where": "device", "scores": "server"})

    def test_unknown_tier_is_rejected(self):
        with self.assertRaises(ValueError):
            wf.derive({"where": "server", "server_needs": ["synced_progress"], "server_tier": "huge"})


class PresumptionTest(unittest.TestCase):
    def test_live_data_presumes_complex(self):
        self.assertEqual(wf.presume_tier(["live_shared"]), "complex")

    def test_plain_sync_presumes_simple(self):
        self.assertEqual(wf.presume_tier(["synced_progress"]), "simple")

    def test_tier_question_only_shows_for_progress_or_live_data(self):
        self.assertNotIn("server_tier", wf.visible_ids({"where": "server", "server_needs": ["accounts"]}))
        self.assertIn("server_tier", wf.visible_ids({"where": "server", "server_needs": ["synced_progress"]}))

    def test_device_branch_asks_scores_not_server_jobs(self):
        ids = wf.visible_ids({"where": "device"})
        self.assertIn("scores", ids)
        self.assertNotIn("server_needs", ids)


class BriefTest(unittest.TestCase):
    def test_device_brief_says_no_server(self):
        text = wf.brief({"runtime": "device", "scores": "none"})
        self.assertIn("only on the buyer's device", text)

    def test_simple_server_brief_names_the_recipe_and_jobs(self):
        text = wf.brief({"runtime": "server", "server_needs": ["accounts", "top_scores"], "server_tier": "simple"})
        self.assertIn("express and sqlite", text)
        self.assertIn("top scores", text)

    def test_complex_tier_builds_the_simple_recipe_until_one_exists(self):
        text = wf.brief({"runtime": "server", "server_needs": ["live_shared"], "server_tier": "complex"})
        self.assertIn("express and sqlite", text)
        self.assertNotIn("managed database", text)

    def test_no_runtime_gives_no_brief(self):
        self.assertEqual(wf.brief({"task": "hello-world"}), "")

    def test_brief_has_no_double_quotes(self):
        self.assertNotIn('"', wf.brief({"runtime": "server", "server_needs": ["live_shared"], "server_tier": "complex"}))

    def test_cli_prints_the_brief(self):
        with tempfile.TemporaryDirectory() as d:
            task = Path(d) / "task.json"
            task.write_text(json.dumps({"runtime": "server", "server_needs": ["accounts"], "server_tier": "simple"}))
            out = subprocess.run([sys.executable, str(ROOT / "scripts" / "wizard_flow.py"), "--brief", str(task)],
                                 capture_output=True, text=True, check=True)
            self.assertIn("express and sqlite", out.stdout)


class WiringTest(unittest.TestCase):
    def test_server_gates_are_added_only_for_a_server(self):
        with_server = serve_web.checks_for(["G1_install_app"], server=True)
        without = serve_web.checks_for(["G1_install_app"])
        self.assertIn("G8_e2e", with_server)
        self.assertIn("G1_install_server", with_server)
        self.assertNotIn("G8_e2e", without)

    def test_flow_is_served_and_saved(self):
        self.assertIn('"/api/wizard-flow"', SERVE_WEB)
        self.assertIn('"runtime": flow["runtime"]', SERVE_WEB)

    def test_wizard_has_a_flow_container_and_sends_the_answers(self):
        self.assertIn('id="f-flow"', HTML)
        self.assertIn("/api/wizard-flow", APP_JS)
        self.assertIn("...flowAnswers()", APP_JS)

    def test_run_sh_adds_the_runtime_brief(self):
        self.assertIn("wizard_flow.py", RUN_SH)


if __name__ == "__main__":
    unittest.main()
