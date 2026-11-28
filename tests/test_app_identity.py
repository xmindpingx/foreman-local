import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import app_identity  # noqa: E402


class SlugifyTest(unittest.TestCase):
    def test_words_become_hyphenated_lowercase(self):
        self.assertEqual(app_identity.slugify("El Otro Lado"), "el-otro-lado")

    def test_accents_and_punctuation_are_dropped(self):
        self.assertEqual(app_identity.slugify("  Café & Co!! "), "cafe-co")


class IdentityTest(unittest.TestCase):
    def test_name_and_slug_are_returned(self):
        self.assertEqual(
            app_identity.identity("El Otro Lado"),
            {"app_name": "El Otro Lado", "app_slug": "el-otro-lado"},
        )

    def test_empty_name_is_rejected(self):
        with self.assertRaises(ValueError):
            app_identity.identity("   ")

    def test_name_with_no_letters_or_digits_is_rejected(self):
        with self.assertRaises(ValueError):
            app_identity.identity("!!!")


class ApplyIdentityTest(unittest.TestCase):
    def test_expo_name_slug_and_package_name_are_set(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "app.json").write_text(json.dumps({"expo": {"name": "app", "slug": "app"}}))
            (root / "package.json").write_text(json.dumps({"name": "app", "version": "1.0.0"}))
            app_identity.apply_identity(root, "El Otro Lado", "el-otro-lado")
            app = json.loads((root / "app.json").read_text())
            pkg = json.loads((root / "package.json").read_text())
            self.assertEqual(app["expo"]["name"], "El Otro Lado")
            self.assertEqual(app["expo"]["slug"], "el-otro-lado")
            self.assertEqual(pkg["name"], "el-otro-lado")
            self.assertEqual(pkg["version"], "1.0.0")

    def test_missing_app_json_still_updates_package_json(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "package.json").write_text(json.dumps({"name": "app"}))
            app_identity.apply_identity(root, "Taco Truck", "taco-truck")
            self.assertEqual(json.loads((root / "package.json").read_text())["name"], "taco-truck")
            self.assertFalse((root / "app.json").exists())

    def test_cli_is_a_no_op_without_app_name(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "package.json").write_text(json.dumps({"name": "app"}))
            task = root / "task.json"
            task.write_text(json.dumps({"task": "hello-world"}))
            app_identity.main([str(root), str(task)])
            self.assertEqual(json.loads((root / "package.json").read_text())["name"], "app")


if __name__ == "__main__":
    unittest.main()
