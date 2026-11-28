import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
NORM = ROOT / "scripts" / "norm_server.py"


def run_norm(run_dir):
    subprocess.run([sys.executable, str(NORM), str(run_dir)], check=True)


class NormServerTests(unittest.TestCase):
    def test_one_line_app_test_with_literal_newlines_is_unescaped(self):
        with tempfile.TemporaryDirectory() as d:
            run = pathlib.Path(d)
            (run / "__tests__").mkdir()
            test = run / "__tests__" / "App.test.js"
            test.write_text("import React from 'react';\\nimport App from '../App';\\ntest('x', () => {});")
            run_norm(run)
            text = test.read_text()
            self.assertIn("\n", text)
            self.assertNotIn("\\n", text)
            self.assertEqual(text.count("\n"), 2)

    def test_multiline_app_test_is_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            run = pathlib.Path(d)
            (run / "__tests__").mkdir()
            test = run / "__tests__" / "App.test.js"
            original = "import App from '../App';\ntest('x', () => {\n  expect(1).toBe(1);\n});\n"
            test.write_text(original)
            run_norm(run)
            self.assertEqual(test.read_text(), original)

    def test_server_files_still_unescaped(self):
        with tempfile.TemporaryDirectory() as d:
            run = pathlib.Path(d)
            (run / "server").mkdir()
            f = run / "server" / "index.js"
            f.write_text("const a = 1;\\nconst b = 2;")
            run_norm(run)
            self.assertEqual(f.read_text(), "const a = 1;\nconst b = 2;")


if __name__ == "__main__":
    unittest.main()
