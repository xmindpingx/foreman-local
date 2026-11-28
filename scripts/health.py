#!/usr/bin/env python3
"""Self health check for ForeManLocal. Read-only: it never generates text or starts a run.
Prints JSON: {"checked_at", "overall", "checks": [{"name", "status": ok|warn|fail, "value", "detail"}]}.
Values are exact measurements. A check that cannot be measured reports "fail" with the error, never an estimate."""
import json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
REQUIRED_MODELS = ["FM_architect:latest", "FM_qwen3:latest"]
REQUIRED_SKILLS = [
    "~/.config/opencode/skills/expo-app-build-repair/SKILL.md",
    "~/.config/opencode/skills/expo-gap-fillers/SKILL.md",
    "~/.config/opencode/skills/expo-command-map/SKILL.md",
    "~/.config/opencode/skills/foreman-express-server/SKILL.md",
]

def get_json(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def run(cmd, cwd=None, timeout=10):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()

def check(name, fn):
    try:
        status, value, detail = fn()
    except Exception as e:  # a failing probe is a fail, with the exact error
        status, value, detail = "fail", None, f"{type(e).__name__}: {e}"
    return {"name": name, "status": status, "value": value, "detail": detail}

def ollama_models():
    tags = get_json(OLLAMA + "/api/tags")
    names = [m["name"] for m in tags.get("models", [])]
    missing = [m for m in REQUIRED_MODELS if m not in names]
    return ("ok" if not missing else "fail"), len(names), ("missing: " + ", ".join(missing)) if missing else "all required models present"

def ollama_loaded():
    ps = get_json(OLLAMA + "/api/ps")
    loaded = [m["name"] for m in ps.get("models", [])]
    return "ok", len(loaded), ", ".join(loaded) or "none loaded"

def disk():
    total, used, free = shutil.disk_usage(ROOT)
    pct = round(used / total * 100, 1) if total else None
    status = "ok" if free > 20 * 1024**3 else ("warn" if free > 5 * 1024**3 else "fail")
    return status, free, f"free bytes {free} of {total} ({pct} percent used)"

def run_driver():
    code, out = run(["pgrep", "-af", "bash scripts/run.sh"])
    lines = [l for l in out.splitlines() if "pgrep" not in l]
    return ("ok", len(lines), "run.sh processes: %d" % len(lines))

def git_state():
    _, head = run(["git", "log", "--oneline", "-1"], cwd=ROOT)
    _, st = run(["git", "status", "--short"], cwd=ROOT)
    untracked = [l for l in st.splitlines() if l.startswith("??")]
    return "ok", head.split()[0] if head else None, f"HEAD {head}; untracked entries: {len(untracked)}"

def opencode_config():
    cfg = json.loads((ROOT / ".opencode" / "opencode.json").read_text())
    agent = cfg.get("agents", {}).get("foreman-local", {})
    return "ok", agent.get("model"), f"foreman-local model {agent.get('model')}; temperature {agent.get('temperature')}"

def skills_present():
    missing = [p for p in REQUIRED_SKILLS if not Path(os.path.expanduser(p)).is_file()]
    return ("ok" if not missing else "fail"), len(REQUIRED_SKILLS) - len(missing), ("missing: " + ", ".join(missing)) if missing else "all required skills present"

def node_tools():
    _, node = run(["node", "--version"])
    _, npm = run(["npm", "--version"])
    return ("ok" if node and npm else "fail"), node, f"node {node}; npm {npm}"

def notify_config():
    p = Path(os.path.expanduser("~/.config/foremanlocal/notify.json"))
    if not p.is_file():
        return "warn", None, "no notify config; alerts are disabled"
    topic = json.loads(p.read_text()).get("topic")
    return ("ok" if topic else "warn"), topic, ("alerts to topic " + topic) if topic else "notify config has no topic"

def console_up():
    get_json("http://127.0.0.1:8092/api/state", timeout=5)
    return "ok", 8092, "console answers on 127.0.0.1:8092"

def main():
    checks = [
        check("ollama_api", lambda: ("ok", OLLAMA, "tags endpoint answered") if get_json(OLLAMA + "/api/tags") is not None else ("fail", None, "no answer")),
        check("ollama_models", ollama_models),
        check("ollama_loaded", ollama_loaded),
        check("node_tools", node_tools),
        check("disk_free", disk),
        check("driver_running", run_driver),
        check("git_state", git_state),
        check("opencode_config", opencode_config),
        check("skills_present", skills_present),
        check("notify_config", notify_config),
        check("console", console_up),
    ]
    order = {"ok": 0, "warn": 1, "fail": 2}
    overall = max((c["status"] for c in checks), key=lambda s: order[s])
    print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "overall": overall, "checks": checks}, indent=2))
    return 0 if overall != "fail" else 1

if __name__ == "__main__":
    sys.exit(main())
