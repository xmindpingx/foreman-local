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


if __name__ == "__main__":
    unittest.main()
