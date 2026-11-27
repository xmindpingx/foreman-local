import unittest

from compactor import prune, secrets_scan


class PruneTests(unittest.TestCase):
    def test_tool_output_dropped_paths_kept(self):
        msgs = [
            {"role": "user", "content": "edit src/app/main.py and decided to keep retries"},
            {"role": "tool", "content": "HUGE_OUTPUT_BLOCK"},
            {"role": "assistant", "content": "ok"},
        ] + [{"role": "user", "content": f"recent {i}"} for i in range(6)]
        out = prune.prune(msgs, keep_turns=6)
        self.assertIn("src/app/main.py", out)
        self.assertNotIn("HUGE_OUTPUT_BLOCK", out)
        self.assertIn("decided", out)

    def test_cap(self):
        msgs = [{"role": "user", "content": "x" * 9000}]
        self.assertLessEqual(len(prune.prune(msgs, keep_turns=0, max_chars=500)), 500)


class SecretsTests(unittest.TestCase):
    def test_clean_text(self):
        self.assertEqual(secrets_scan.scan_text("refactor the compactor module"), [])

    def test_private_key_detected(self):
        self.assertIn("private_key", secrets_scan.scan_text("-----BEGIN RSA PRIVATE KEY-----"))

    def test_openai_style_detected(self):
        self.assertIn("openai_style", secrets_scan.scan_text("sk-" + "a" * 24))

    def test_list_content_scanned(self):
        msgs = [{"role": "user", "content": [{"type": "text", "text": "password: hunter22xx"}]}]
        self.assertIn("assignment", secrets_scan.scan_messages(msgs))


if __name__ == "__main__":
    unittest.main()
