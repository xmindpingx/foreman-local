import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_rotation as br  # noqa: E402

TEST_QUOTA = "TEST-ONLY quota message"  # a test fixture, not a real service message


class TestOrder(unittest.TestCase):
    def test_order_matches_spec(self):
        self.assertEqual(br.ORDER["ios"], ["expo-eas", "codemagic", "github-macos"])
        self.assertEqual(br.ORDER["android"], ["expo-eas", "github-linux"])


class TestNextService(unittest.TestCase):
    def test_next_service_starts_at_first(self):
        self.assertEqual(br.next_service("ios", set()), "expo-eas")

    def test_next_service_skips_exhausted(self):
        self.assertEqual(br.next_service("ios", {"expo-eas"}), "codemagic")

    def test_next_service_none_when_all_exhausted(self):
        self.assertIsNone(br.next_service("android", {"expo-eas", "github-linux"}))

    def test_unknown_platform_raises(self):
        with self.assertRaises(ValueError):
            br.next_service("windows", set())


class TestClassifyFailure(unittest.TestCase):
    def test_empty_output_is_other(self):
        self.assertEqual(br.classify_failure("", 1, patterns=[TEST_QUOTA]), "other")

    def test_unknown_quota_wording_is_other(self):
        self.assertEqual(br.classify_failure("some new message", 1, patterns=[TEST_QUOTA]), "other")

    def test_known_quota_message_is_quota(self):
        self.assertEqual(br.classify_failure(TEST_QUOTA, 1, patterns=[TEST_QUOTA]), "quota")

    def test_default_patterns_empty_means_everything_is_other(self):
        self.assertEqual(br.QUOTA_PATTERNS, [])
        self.assertEqual(br.classify_failure(TEST_QUOTA, 1), "other")



class TestRecordEvent(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.log = Path(self._tmp.name) / "build-rotation.jsonl"

    def tearDown(self):
        self._tmp.cleanup()

    def test_record_event_appends_one_line(self):
        import json
        br.record_event(self.log, "ios", "expo-eas", "start", "begin")
        lines = self.log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        rec = json.loads(lines[0])
        self.assertEqual(rec["event"], "start")
        self.assertEqual(rec["platform"], "ios")

    def test_record_event_raises_on_missing_directory(self):
        bad = Path(self._tmp.name) / "no-such-dir" / "build-rotation.jsonl"
        with self.assertRaises(FileNotFoundError):
            br.record_event(bad, "ios", "expo-eas", "start", "begin")


if __name__ == "__main__":
    unittest.main()
