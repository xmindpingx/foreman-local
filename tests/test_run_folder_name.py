import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import app_identity  # noqa: E402
import serve_web  # noqa: E402

RUN_SH = (ROOT / "scripts" / "run.sh").read_text(encoding="utf-8")


class RunPrefixTest(unittest.TestCase):
    def test_app_slug_and_variation_make_the_prefix(self):
        self.assertEqual(
            app_identity.run_prefix({"app_slug": "el-otro-lado", "task": "hello-world"}),
            "el-otro-lado-base",
        )
        self.assertEqual(
            app_identity.run_prefix({"app_slug": "el-otro-lado", "task": "hello-world", "addons": ["dark_mode"]}),
            "el-otro-lado-dark",
        )

    def test_without_an_app_name_the_task_alone_is_used(self):
        self.assertEqual(app_identity.run_prefix({"task": "hello-world"}), "hello-world")
        self.assertEqual(app_identity.run_prefix({"app_slug": "", "task": "hello-world"}), "hello-world")

    def test_cli_prints_the_prefix_for_a_task_file(self):
        with tempfile.TemporaryDirectory() as d:
            task = Path(d) / "task.json"
            task.write_text(json.dumps({"app_slug": "taco-truck", "task": "hello-world", "addons": ["image_gallery", "dark_mode"]}))
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "app_identity.py"), "--prefix", str(task)],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(out.stdout.strip(), "taco-truck-dark-gallery")


class CurrentRunTest(unittest.TestCase):
    def test_newest_run_for_the_app_and_variation_is_found(self):
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d)
            for name in (
                "el-otro-lado-base-20261127-000001",
                "el-otro-lado-base-20261127-000009",
                "el-otro-lado-dark-20261127-000020",
                "hello-world-20261127-000030",
                "taco-truck-base-20261127-000040",
            ):
                (runs / name).mkdir()
            found = serve_web.current_run({"app_slug": "el-otro-lado", "task": "hello-world"}, runs)
            self.assertEqual(found, "el-otro-lado-base-20261127-000009")


class RunShTest(unittest.TestCase):
    def test_run_folder_uses_the_prefix(self):
        self.assertIn('app_identity.py" --prefix', RUN_SH)


if __name__ == "__main__":
    unittest.main()
