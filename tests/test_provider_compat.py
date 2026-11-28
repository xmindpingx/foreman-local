import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import serve_web  # noqa: E402
import wizard_flow as wf  # noqa: E402

GROUPS = {"styling": ["nativewind", "tamagui"], "auth": ["supabase", "firebase"]}
EXCLUDES = ((("styling", "tamagui"), ("auth", "firebase")),)
WEB = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
SERVE = (ROOT / "scripts" / "serve_web.py").read_text(encoding="utf-8")


class ProviderCompatTests(unittest.TestCase):
    def test_no_choice_keeps_every_option(self):
        with mock.patch.object(wf, "PROVIDER_EXCLUDES", EXCLUDES):
            self.assertEqual(wf.compatible_options(GROUPS, "auth", {}), ["supabase", "firebase"])

    def test_chosen_provider_hides_the_option_it_excludes(self):
        with mock.patch.object(wf, "PROVIDER_EXCLUDES", EXCLUDES):
            self.assertEqual(wf.compatible_options(GROUPS, "auth", {"styling": "tamagui"}), ["supabase"])
            self.assertEqual(wf.compatible_options(GROUPS, "styling", {"auth": "firebase"}), ["nativewind"])

    def test_check_rejects_a_conflicting_pair(self):
        with mock.patch.object(wf, "PROVIDER_EXCLUDES", EXCLUDES):
            with self.assertRaises(ValueError):
                wf.check_providers(GROUPS, {"styling": "tamagui", "auth": "firebase"})
            wf.check_providers(GROUPS, {"styling": "nativewind", "auth": "firebase"})

    def test_normalize_picks_first_compatible_when_default_conflicts(self):
        starters = {"s": {"label": "s", "providers": GROUPS}}
        with mock.patch.object(wf, "PROVIDER_EXCLUDES", EXCLUDES), mock.patch.object(serve_web, "STARTERS", starters):
            got = serve_web.normalize_providers("s", {"styling": "tamagui"})
            self.assertEqual(got, {"styling": "tamagui", "auth": "supabase"})

    def test_normalize_rejects_an_explicit_conflict(self):
        starters = {"s": {"label": "s", "providers": GROUPS}}
        with mock.patch.object(wf, "PROVIDER_EXCLUDES", EXCLUDES), mock.patch.object(serve_web, "STARTERS", starters):
            with self.assertRaises(ValueError):
                serve_web.normalize_providers("s", {"styling": "tamagui", "auth": "firebase"})

    def test_starters_payload_carries_the_exclusions_and_the_page_uses_them(self):
        self.assertIn("excludes", SERVE)
        self.assertIn("excludes", WEB)
        self.assertIn("compatibleOptions", WEB)


if __name__ == "__main__":
    unittest.main()
