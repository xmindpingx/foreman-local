import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_rotate as bra  # noqa: E402


class TestDryRun(unittest.TestCase):
    def test_dry_run_prints_order_and_does_not_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "build-rotation.jsonl"
            out = io.StringIO()
            with mock.patch.object(bra, "run_service", side_effect=AssertionError("must not build")):
                rc = bra.cli(["--platform", "ios", "--dry-run"], log_path=log, out=out)
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertLess(text.index("expo-eas"), text.index("codemagic"))
            import json
            events = [json.loads(l)["event"] for l in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(events, ["stop"])


class TestRunFlag(unittest.TestCase):
    def test_real_build_requires_run_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "build-rotation.jsonl"
            out = io.StringIO()
            with mock.patch.object(bra, "run_service", side_effect=AssertionError("must not build")):
                rc = bra.cli(["--platform", "ios"], log_path=log, out=out)
            self.assertEqual(rc, 3)
            self.assertIn("--run", out.getvalue())
            self.assertFalse(log.exists())

    def test_run_flag_starts_the_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "build-rotation.jsonl"
            with mock.patch.object(bra, "run_service", return_value=(0, "ok")) as rs:
                rc = bra.cli(["--platform", "ios", "--run"], log_path=log, out=io.StringIO())
            self.assertEqual(rc, 0)
            rs.assert_called_once_with("expo-eas", "ios")


if __name__ == "__main__":
    unittest.main()
