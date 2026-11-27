import importlib.util
import json
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("apply_overrides", ROOT / "scripts" / "apply_overrides.py")
ao = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ao)


class OverrideTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(ao, "LIVE", self.tmp / "overrides.json"),
                        mock.patch.object(ao, "OUT", self.tmp / "opencode.json")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_defaults_all_on(self):
        values = ao.effective_values()
        for on in ("lock_providers_to_ollama", "block_plugin_model_rescue", "pin_hidden_agents_local",
                   "register_foreman_local", "block_autocorrect_plugin"):
            self.assertTrue(values[on], on)
        self.assertFalse(values["block_opencode_snip_plugin"])

    def test_required_forced_on_even_if_live_says_off(self):
        (self.tmp / "overrides.json").write_text(json.dumps({"overrides": {"pin_hidden_agents_local": False}}))
        self.assertTrue(ao.effective_values()["pin_hidden_agents_local"])

    def test_save_refuses_required_off(self):
        ok, msg = ao.save_values({"lock_providers_to_ollama": False})
        self.assertFalse(ok)
        self.assertIn("required", msg)

    def test_save_rejects_unknown_and_non_bool(self):
        self.assertFalse(ao.save_values({"nope": True})[0])
        self.assertFalse(ao.save_values({"block_plugin_model_rescue": "yes"})[0])

    def test_optional_off_removes_its_policy(self):
        ok, _ = ao.save_values({"block_plugin_model_rescue": False})
        self.assertTrue(ok)
        out = json.loads((self.tmp / "opencode.json").read_text())
        resources = [p["resource"] for p in out["policies"]]
        self.assertNotIn(ao.MODEL_RESCUE, resources)
        self.assertIn("ollama", resources)

    def test_generated_config_pins_local_models(self):
        out = ao.build(ao.effective_values())
        self.assertEqual(out["agents"]["compaction"]["model"], "ollama/FM_architect")
        self.assertEqual(out["agents"]["general"]["model"], "ollama/FM_coder")
        self.assertEqual(out["enabled_providers"], ["ollama", "ollama-compact"])
        self.assertIn({"action": "provider.use", "resource": "*", "effect": "deny"}, out["policies"])

    def test_describe_shape(self):
        d = ao.describe()
        self.assertEqual({"id", "label", "description", "type", "required", "value"}, set(d[0]))


if __name__ == "__main__":
    unittest.main()


def test_auto_compaction_off_by_default():
    import apply_overrides as ao
    values = ao.effective_values()
    assert values["disable_auto_compaction"] is True
    assert ao.build(values)["compaction"]["auto"] is False


def test_auto_compaction_toggle_can_be_turned_off():
    import apply_overrides as ao
    values = dict(ao.effective_values(), disable_auto_compaction=False)
    assert "auto" not in ao.build(values).get("compaction", {})
