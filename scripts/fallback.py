#!/usr/bin/env python3
"""Overnight local-failure decision. Cloud is allowed only when local is down, cloud_escalation is
true, and a zero-billing pool entry is enabled and verified. Otherwise the run stops and is recorded.

  fallback.py check      prints JSON; exit 0 = local ok, 3 = stop (see reason)
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TASK = ROOT / "data" / "task.json"
OLLAMA = "http://127.0.0.1:11434"
NEEDED_MODEL = "FM_coder"


def ollama_state(base=OLLAMA):
    """(up, loaded_models). Unreachable or unreadable means down."""
    try:
        with urllib.request.urlopen(base + "/api/ps", timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except (OSError, ValueError):
        return False, []
    return True, [m.get("name", "").split(":")[0] for m in data.get("models", [])]


def decide(task, up, loaded, pool_entry):
    """Returns (action, reason). action is 'local' or 'stop'. 'cloud' is never returned here:
    wiring a pool entry into OpenCode is a separate, owner-approved step."""
    if up and NEEDED_MODEL in loaded:
        return "local", "local model loaded"
    if up:
        return "local", f"Ollama up; {NEEDED_MODEL} not loaded yet (OpenCode will load it)"
    if not task.get("cloud_escalation"):
        return "stop", "Ollama down and cloud_escalation is false"
    if pool_entry is None:
        return "stop", "Ollama down; no verified zero-billing pool entry available"
    return "stop", "Ollama down; pool entry exists but cloud execution is not wired (owner approval needed)"


def check():
    from compactor import config as cfg_mod, pool
    task = json.loads(TASK.read_text(encoding="utf-8"))
    up, loaded = ollama_state()
    entry = pool.pick(cfg_mod.load("cloud_pool")) if not up and task.get("cloud_escalation") else None
    action, reason = decide(task, up, loaded, entry)
    return {"action": action, "reason": reason, "ollama_up": up, "loaded": loaded,
            "cloud_escalation": bool(task.get("cloud_escalation"))}


if __name__ == "__main__":
    if sys.argv[1:] != ["check"]:
        print(__doc__)
        sys.exit(2)
    result = check()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["action"] == "local" else 3)
