import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import jury

class JuryTests(unittest.TestCase):
    def test_checks_read_from_build_lint_test_keys(self):
        task = {"task": "t", "build": "b", "lint": "l", "test": "t", "goal": "x"}
        self.assertEqual(jury.resolve_checks(task), {"build": "b", "lint": "l", "test": "t"})

    def test_explicit_checks_map_wins(self):
        self.assertEqual(jury.resolve_checks({"checks": {"x": "y"}, "build": "b"}), {"x": "y"})

    def test_verdict_carries_model_and_requires_all_checks(self):
        ok = {"build": {"ok": True, "output": ""}}
        bad = {"build": {"ok": True, "output": ""}, "test": {"ok": False, "output": ""}}
        self.assertEqual(jury.build_verdict({"task": "t"}, ok, "FM_coder", "ts")["verdict"], "PASS")
        self.assertEqual(jury.build_verdict({"task": "t"}, bad, "FM_coder", "ts")["verdict"], "FAIL")
        self.assertEqual(jury.build_verdict({"task": "t"}, ok, "FM_coder", "ts")["model"], "FM_coder")

    def test_empty_results_is_fail(self):
        self.assertEqual(jury.build_verdict({"task": "t"}, {}, None, "ts")["verdict"], "FAIL")

    def test_model_from_flag_or_env_never_guessed(self):
        self.assertEqual(jury.resolve_model(["--model", "FM_coder"], {}), "FM_coder")
        self.assertEqual(jury.resolve_model([], {"FM_MODEL": "FM_architect"}), "FM_architect")
        self.assertIsNone(jury.resolve_model([], {}))

    def test_run_uses_given_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ok, out = jury.run("pwd", cwd=d)
            self.assertTrue(ok)
            self.assertEqual(os.path.realpath(out), os.path.realpath(d))

    def test_load_task_prefers_run_folder(self):
        import tempfile, json as _json
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "data"))
            with open(os.path.join(d, "data", "task.json"), "w") as fh:
                _json.dump({"task": "from-run"}, fh)
            self.assertEqual(jury.load_task(d)["task"], "from-run")


    def test_clean_env_drops_npm_settings(self):
        env = jury.clean_env({"PATH": "/bin", "npm_config_allow_scripts": "true", "NPM_CONFIG_PREFIX": "/x", "HOME": "/h"})
        self.assertEqual(env["PATH"], "/bin")
        self.assertEqual(env["HOME"], "/h")
        self.assertNotIn("npm_config_allow_scripts", env)
        self.assertNotIn("NPM_CONFIG_PREFIX", env)
        self.assertEqual(env["NPM_CONFIG_USERCONFIG"], os.devnull)

    def test_clip_keeps_start_and_end(self):
        out = "FIRST-ERROR" + "x" * 5000 + "LAST-LINE"
        clipped = jury.clip(out)
        self.assertTrue(clipped.startswith("FIRST-ERROR"))
        self.assertTrue(clipped.endswith("LAST-LINE"))
        self.assertIn("characters omitted", clipped)
        self.assertEqual(jury.clip("short"), "short")

if __name__ == "__main__":
    unittest.main()
