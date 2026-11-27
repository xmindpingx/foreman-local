import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("fallback", ROOT / "scripts" / "fallback.py")
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)


class FallbackTests(unittest.TestCase):
    def test_local_up_runs_local(self):
        self.assertEqual(fb.decide({}, True, ["FM_coder"], None)[0], "local")

    def test_down_without_escalation_stops(self):
        self.assertEqual(fb.decide({"cloud_escalation": False}, False, [], None)[0], "stop")

    def test_down_with_escalation_but_no_pool_stops(self):
        action, reason = fb.decide({"cloud_escalation": True}, False, [], None)
        self.assertEqual(action, "stop")
        self.assertIn("no verified zero-billing", reason)

    def test_never_returns_cloud(self):
        self.assertEqual(fb.decide({"cloud_escalation": True}, False, [], {"id": "x"})[0], "stop")


if __name__ == "__main__":
    unittest.main()
