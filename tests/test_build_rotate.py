import sys
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_rotate as bra  # noqa: E402

TEST_QUOTA = "TEST-ONLY quota message"


def fake_runner(results):
    calls = []

    def runner(service, platform):
        calls.append(service)
        return results[service]

    runner.calls = calls
    return runner


class TestMain(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.log = Path(self._tmp.name) / "build-rotation.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def events(self):
        return [json.loads(l) for l in self.log.read_text(encoding="utf-8").splitlines()]

    def test_quota_then_success_switches_once(self):
        runner = fake_runner({"expo-eas": (1, TEST_QUOTA), "codemagic": (0, "ok")})
        rc = bra.main("ios", runner, self.log, patterns=[TEST_QUOTA])
        self.assertEqual(rc, 0)
        pairs = [(e["service"], e["event"]) for e in self.events()]
        self.assertIn(("expo-eas", "quota"), pairs)
        self.assertIn(("codemagic", "done"), pairs)

    def test_network_failure_does_not_switch(self):
        runner = fake_runner({"expo-eas": (1, "network timeout")})
        rc = bra.main("ios", runner, self.log, patterns=[TEST_QUOTA])
        self.assertEqual(rc, 1)
        self.assertEqual(runner.calls, ["expo-eas"])
        events = [e["event"] for e in self.events()]
        self.assertIn("stop", events)
        self.assertNotIn("quota", events)

    def test_all_exhausted_exits_2(self):
        runner = fake_runner({"expo-eas": (1, TEST_QUOTA), "github-linux": (1, TEST_QUOTA)})
        rc = bra.main("android", runner, self.log, patterns=[TEST_QUOTA])
        self.assertEqual(rc, 2)
        self.assertEqual(self.events()[-1]["event"], "stop")


if __name__ == "__main__":
    unittest.main()
