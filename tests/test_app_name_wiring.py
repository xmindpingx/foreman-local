import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import serve_web  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


class TaskIdentityTest(unittest.TestCase):
    def test_wizard_name_becomes_name_and_slug(self):
        ident = serve_web.task_identity({"app_name": "El Otro Lado"})
        self.assertEqual(ident, {"app_name": "El Otro Lado", "app_slug": "el-otro-lado"})

    def test_missing_name_is_rejected(self):
        with self.assertRaises(ValueError):
            serve_web.task_identity({})


class WizardFieldTest(unittest.TestCase):
    def test_name_field_is_required_and_first_in_task_basics(self):
        self.assertIn('id="f-appname"', HTML)
        self.assertIn('id="f-appname" required', HTML)
        self.assertLess(HTML.index('id="f-appname"'), HTML.index('id="f-slug"'))

    def test_app_js_sends_the_name(self):
        self.assertIn('app_name: val("f-appname")', APP_JS)


class RunWiringTest(unittest.TestCase):
    def test_run_applies_the_name_after_scaffold(self):
        scaffold = RUN_SH.index("scaffolded the Expo default template")
        apply_at = RUN_SH.index('app_identity.py" "$RUN_DIR"')
        phase1 = RUN_SH.index("# Phase 1: the architect")
        self.assertLess(scaffold, apply_at)
        self.assertLess(apply_at, phase1)

    def test_run_sh_still_parses(self):
        r = subprocess.run(["bash", "-n", str(ROOT / "scripts" / "run.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
