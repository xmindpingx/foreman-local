import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts" / "react_check.py"
sys.path.insert(0, str(ROOT / "scripts"))
import react_check  # noqa: E402


def make_run(d, declared, installed):
    run = pathlib.Path(d)
    (run / "package.json").write_text(json.dumps({"dependencies": declared}))
    for name, version in installed.items():
        pkg = run / "node_modules" / name
        pkg.mkdir(parents=True)
        (pkg / "package.json").write_text(json.dumps({"name": name, "version": version}))
    return run


class ReactCheckTests(unittest.TestCase):
    def test_matching_versions_pass(self):
        with tempfile.TemporaryDirectory() as d:
            run = make_run(d, {"react": "19.2.0", "react-dom": "19.2.0"},
                           {"react": "19.2.0", "react-dom": "19.2.0"})
            self.assertEqual(react_check.problems(run), [])

    def test_installed_react_ahead_of_react_dom_is_reported(self):
        # the #527 cause seen in the hello-world run: react 19.3.1, react-dom 19.2.0
        with tempfile.TemporaryDirectory() as d:
            run = make_run(d, {"react": "^19.3.1", "react-dom": "19.2.0"},
                           {"react": "19.3.1", "react-dom": "19.2.0"})
            found = react_check.problems(run)
            self.assertEqual(len(found), 1)
            self.assertIn("19.3.1", found[0])
            self.assertIn("19.2.0", found[0])

    def test_stale_install_against_package_json_is_reported(self):
        # package.json already says 19.2.0 but node_modules still has 19.3.1
        with tempfile.TemporaryDirectory() as d:
            run = make_run(d, {"react": "19.2.0", "react-dom": "19.2.0"},
                           {"react": "19.3.1", "react-dom": "19.2.0"})
            self.assertTrue(react_check.problems(run))

    def test_missing_node_modules_is_not_a_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            run = pathlib.Path(d)
            (run / "package.json").write_text(json.dumps({"dependencies": {"react": "19.2.0"}}))
            self.assertEqual(react_check.problems(run), [])

    def test_cli_exits_nonzero_on_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            run = make_run(d, {"react": "19.3.1", "react-dom": "19.2.0"},
                           {"react": "19.3.1", "react-dom": "19.2.0"})
            r = subprocess.run([sys.executable, str(CHECK), str(run)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("react", r.stdout)

    def test_cli_exits_zero_when_clean(self):
        with tempfile.TemporaryDirectory() as d:
            run = make_run(d, {"react": "19.2.0", "react-dom": "19.2.0"},
                           {"react": "19.2.0", "react-dom": "19.2.0"})
            r = subprocess.run([sys.executable, str(CHECK), str(run)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
