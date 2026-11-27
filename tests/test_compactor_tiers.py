import unittest

from compactor import tiers

BASE = dict(task_state="ok", resident_loaded=False, fm_loaded=False, gpu_busy_pct=0,
            fits_loaded=False, cloud_mode="auto", local_only=False,
            cloud_entry={"id": "x"}, secrets_clean=True)


class TierTests(unittest.TestCase):
    def test_resident_first(self):
        self.assertEqual(tiers.choose(**dict(BASE, resident_loaded=True, fm_loaded=True, fits_loaded=True))[0], "resident")

    def test_loaded_fm_when_gpu_free_and_fits(self):
        self.assertEqual(tiers.choose(**dict(BASE, fm_loaded=True, fits_loaded=True))[0], "loaded_fm")

    def test_busy_gpu_falls_to_cloud(self):
        self.assertEqual(tiers.choose(**dict(BASE, fm_loaded=True, fits_loaded=True, gpu_busy_pct=80))[0], "cloud")

    def test_cloud_blocked_by_local_only_or_secrets(self):
        self.assertEqual(tiers.choose(**dict(BASE, local_only=True))[0], "prune")
        self.assertEqual(tiers.choose(**dict(BASE, secrets_clean=False))[0], "prune")
        self.assertEqual(tiers.choose(**dict(BASE, cloud_mode="off"))[0], "prune")

    def test_task_state_never_reaches_cloud(self):
        for state in ("missing", "stale", "shared"):
            tier, reason = tiers.choose(**dict(BASE, task_state=state, resident_loaded=True))
            self.assertEqual(tier, "prune")
            self.assertEqual(reason, "task_state_" + state)

    def test_no_pool_entry_prunes(self):
        self.assertEqual(tiers.choose(**dict(BASE, cloud_entry=None))[0], "prune")


if __name__ == "__main__":
    unittest.main()
