"""Tier choice for one compaction. Order: task-state guard, resident small model, loaded FM model, cloud pool, deterministic prune.
Missing, stale or shared task state never reaches cloud. The caller waits before asking for prune-only."""

TIERS = ("resident", "loaded_fm", "cloud", "prune")


def choose(*, task_state, resident_loaded, fm_loaded, gpu_busy_pct, fits_loaded,
           cloud_mode, local_only, cloud_entry, secrets_clean, threshold=80):
    """Return (tier, reason). reason is None unless the tier is prune."""
    if task_state in ("missing", "stale", "shared"):
        return "prune", "task_state_" + task_state
    if resident_loaded:
        return "resident", None
    if fm_loaded and gpu_busy_pct < threshold and fits_loaded:
        return "loaded_fm", None
    if cloud_mode == "auto" and not local_only and secrets_clean and cloud_entry is not None:
        return "cloud", None
    return "prune", "no_tier_available"
