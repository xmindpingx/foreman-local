import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import addons  # noqa: E402
import addon_placeholders  # noqa: E402
import apply_addons  # noqa: E402


def task(**extra):
    base = {"app_name": "El Otro Lado", "task": "daddy-do", "goal": "The app installs",
            "feature_logic": "Remind me to pay rent on the 1st.",
            "addons": ["dark_mode", "notifications", "drizzle_orm"],
            "feature_choices": {"notify_provider": "expo_notifications"}}
    base.update(extra)
    return base


class ApplyAddonsTest(unittest.TestCase):
    def run_apply(self, t):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        run = Path(d.name) / "run"
        (run / "data").mkdir(parents=True)
        task_path = run / "data" / "task.json"
        task_path.write_text(json.dumps(t), encoding="utf-8")
        rc = apply_addons.main(["apply_addons.py", str(run), str(task_path), "--skip-install"])
        return run, rc

    def test_copies_the_chosen_add_on_and_its_test(self):
        run, rc = self.run_apply(task())
        self.assertEqual(rc, 0)
        self.assertTrue((run / "src" / "addons" / "theme.ts").is_file())
        self.assertTrue((run / "__tests__" / "theme.test.js").is_file())
        self.assertTrue((run / "src" / "addons" / "notifications.ts").is_file())
        self.assertFalse((run / "src" / "addons" / "addon.json").exists())

    def test_config_has_every_placeholder(self):
        run, _ = self.run_apply(task())
        config = (run / "src" / "addons" / "config.ts").read_text(encoding="utf-8")
        self.assertIn('export const APP_NAME = "El Otro Lado";', config)
        self.assertIn('export const APP_DESCRIPTION = "Remind me to pay rent on the 1st.";', config)
        self.assertIn('CONTACT_DETAILS = { phone: "", address: "", website: "" };', config)
        self.assertIn("export const REMINDER_HOUR = 9;", config)
        self.assertIn('export const DATA = { table: "todos", titleColumn: "title", backupPrefix: "todos" };', config)
        self.assertIn('notify: "expo_notifications",', config)
        for name, _, _ in addon_placeholders.PLACEHOLDERS:
            self.assertIn(name, config)

    def test_skips_drizzle_and_records_it(self):
        run, _ = self.run_apply(task())
        record = json.loads((run / "data" / "addons-applied.json").read_text(encoding="utf-8"))
        self.assertEqual(record["applied"], ["dark_mode", "notifications"])
        self.assertEqual(record["skipped"], ["drizzle_orm"])

    def test_notifications_set_to_none_is_skipped(self):
        run, _ = self.run_apply(task(feature_choices={"notify_provider": "none"}))
        record = json.loads((run / "data" / "addons-applied.json").read_text(encoding="utf-8"))
        self.assertNotIn("notifications", record["applied"])
        self.assertFalse((run / "src" / "addons" / "notifications.ts").exists())

    def test_packages_come_from_the_add_ons(self):
        run, _ = self.run_apply(task(addons=["notifications", "background_tasks", "sqlite_backup"]))
        record = json.loads((run / "data" / "addons-applied.json").read_text(encoding="utf-8"))
        self.assertEqual(record["packages"], [
            "expo-notifications", "expo-task-manager", "expo-background-task",
            "expo-sharing", "expo-document-picker",
        ])

    def test_no_add_ons_still_writes_config(self):
        run, rc = self.run_apply(task(addons=[]))
        self.assertEqual(rc, 0)
        self.assertTrue((run / "src" / "addons" / "config.ts").is_file())

    def test_every_built_add_on_has_a_manifest_and_a_test(self):
        for key in addons.ADDON_KEYS:
            if key in apply_addons.NOT_BUILT:
                continue
            folder = ROOT / "templates" / "addons" / key
            self.assertTrue((folder / "addon.json").is_file(), key)
            self.assertTrue(any((folder / "__tests__").iterdir()), key)


class PlaceholderBriefTest(unittest.TestCase):
    def test_brief_names_every_placeholder_without_double_quotes(self):
        text = addon_placeholders.brief_text()
        for name, _, _ in addon_placeholders.PLACEHOLDERS:
            self.assertIn(name, text)
        self.assertNotIn('"', text)

    def test_every_add_on_prompt_carries_the_placeholders(self):
        brief = addons.addon_brief(["dark_mode"])
        self.assertIn("APP_NAME", brief)
        self.assertIn("REMINDER_HOUR", brief)
        self.assertNotIn('"', brief)




class WiringTest(unittest.TestCase):
    def test_every_built_add_on_has_a_wiring_step(self):
        for key in addons.ADDON_KEYS:
            if key in apply_addons.NOT_BUILT:
                continue
            self.assertTrue(addons.wiring_for(key), key)

    def test_brief_carries_the_wiring_steps(self):
        brief = addons.addon_brief(["notifications", "sqlite_backup"])
        self.assertIn("Wire them in:", brief)
        self.assertIn("scheduleReminder", brief)
        self.assertIn("restoreBackup", brief)
        self.assertNotIn('"', brief)


if __name__ == "__main__":
    unittest.main()
