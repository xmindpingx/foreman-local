#!/usr/bin/env python3
"""ForeManLocal overrides: a registry of managed settings written to .opencode/opencode.json.

Defaults: config/overrides.default.json (committed). Live values: config/overrides.json (gitignored).
Generated: .opencode/opencode.json (gitignored). The committed opencode.json is never touched.

Required overrides are always on; save_values() refuses to turn one off.
Adding an override = one REGISTRY entry; the aistats page renders from --describe.

  apply_overrides.py            write the generated config
  apply_overrides.py --check    print the generated config, write nothing
  apply_overrides.py --describe print the registry with current values (JSON)
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = ROOT / "config" / "overrides.default.json"
LIVE = ROOT / "config" / "overrides.json"
OUT = ROOT / ".opencode" / "opencode.json"
ARCH = "ollama/FM_architect"
CODER = "ollama/FM_coder"
MODEL_RESCUE = "/home/dad/.config/opencode/plugins/model-rescue.ts"


def _ollama_only():
    return {"enabled_providers": ["ollama", "ollama-compact"],
            "policies": [{"action": "provider.use", "resource": "*", "effect": "deny"},
                         {"action": "provider.use", "resource": "ollama", "effect": "allow"},
                         {"action": "provider.use", "resource": "ollama-compact", "effect": "allow"}]}


def _no_rescue():
    return {"policies": [{"action": "plugin.use", "resource": MODEL_RESCUE, "effect": "deny"}]}


def _local_agents():
    return {"agents": {"compaction": {"model": ARCH}, "title": {"model": ARCH},
                       "summary": {"model": ARCH}, "explore": {"model": ARCH},
                       "general": {"model": CODER}}}


def _foreman_local():
    """Register the foreman agent in config. OpenCode does not load .opencode/agents/*.md, so the markdown
    body (the spec in .opencode/agents/foreman-local.md) is read here and passed as the agent prompt."""
    text = (ROOT / ".opencode" / "agents" / "foreman-local.md").read_text(encoding="utf-8")
    parts = text.split("---", 2)
    body = parts[2].strip() if len(parts) == 3 else text.strip()
    return {"agents": {"foreman-local": {"model": ARCH, "mode": "primary", "temperature": 0.15,
                                         "description": "Overnight autonomous local-coding foreman (ForeManLocal).",
                                         "prompt": body}}}


def _plugin_block(resource):
    """Deny loading one global OpenCode plugin for ForeManLocal runs (policy plugin.use on its resource)."""
    def patch():
        return {"policies": [{"action": "plugin.use", "resource": resource, "effect": "deny"}]}
    return patch


_GLOBAL_PLUGIN_BLOCKS = [
    ("block_autocorrect_plugin", "Block autocorrect prompt rewriter",
     "Autocorrect rewrites every prompt through qwen2.5:3b on the main Ollama server, which evicts the coder model. It can also change the task text. Blocked by default for ForeManLocal.",
     "/home/dad/.config/opencode/plugins/autocorrect.ts", True),
    ("block_subagent_reporter_plugin", "Block subagent-reporter plugin",
     "Global reporter plugin. Left on by default.",
     "/home/dad/.config/opencode/plugins/subagent-reporter.ts", False),
    ("block_gpu_lease_stub_plugin", "Block gpu-lease plugin (inert stub)",
     "Global gpu-lease plugin. The GPU lock itself is GOD_MODE/tools/gpu_lock.py. Left on by default.",
     "/home/dad/.config/opencode/plugins/gpu-lease.ts", False),
    ("block_opencode_snip_plugin", "Block opencode-snip plugin",
     "Third-party npm plugin loaded globally. Left on by default. Policy resource is its npm id; unverified.",
     "opencode-snip@3.0.1", False),
    ("block_opencode_handoff_plugin", "Block opencode-handoff plugin",
     "Third-party npm plugin loaded globally. Left on by default. Policy resource is its npm id; unverified.",
     "opencode-handoff@0.7.0", False),
    ("block_tokenscope_plugin", "Block tokenscope plugin",
     "Third-party npm plugin loaded globally. Left on by default. Policy resource is its npm id; unverified.",
     "@ramtinj95/opencode-tokenscope@2.1.0", False),
    ("block_context7_plugin", "Block context7 plugin",
     "Third-party npm plugin loaded globally. Left on by default. Policy resource is its npm id; unverified.",
     "@upstash/context7-opencode@latest", False),
    ("block_agent_memory_plugin", "Block agent-memory plugin",
     "Third-party npm plugin loaded globally. Left on by default. Policy resource is its npm id; unverified.",
     "opencode-agent-memory", False),
]
_PLUGIN_ENTRIES = [
    {"id": pid, "label": label, "description": desc, "type": "checkbox", "required": False,
     "default": default, "patch": _plugin_block(resource)}
    for pid, label, desc, resource, default in _GLOBAL_PLUGIN_BLOCKS
]


CONTEXT7_KEY_FILE = Path(os.path.expanduser("~/.config/foremanlocal/context7key.txt"))


def _context7_mcp():
    """Remote Context7 MCP server, authenticated with the API key kept outside the repo.

    The key is read at build time and written only into the generated .opencode/opencode.json (gitignored,
    mode 0600). It is never written to the committed opencode.json or to config/.
    """
    try:
        key = CONTEXT7_KEY_FILE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        raise RuntimeError(f"Context7 is on but the key file is missing: {CONTEXT7_KEY_FILE}")
    if not key or any(ch.isspace() for ch in key):
        raise RuntimeError(f"Context7 key file is empty or has whitespace: {CONTEXT7_KEY_FILE}")
    return {"mcp": {"servers": {"context7": {"type": "remote", "url": "https://mcp.context7.com/mcp",
                                             "headers": {"Authorization": f"Bearer {key}"}}}}}


REGISTRY = [
    {"id": "context7_mcp", "label": "Connect Context7 docs (API key)",
     "description": "Adds the remote Context7 MCP server with the API key from ~/.config/foremanlocal/context7key.txt. "
                    "Docs queries leave the machine.",
     "type": "checkbox", "required": False, "default": False, "patch": _context7_mcp},
    {"id": "lock_providers_to_ollama", "label": "Lock providers to Ollama",
     "description": "Only the ollama provider may be used. Every other provider is denied.",
     "type": "checkbox", "required": True, "patch": _ollama_only},
    {"id": "block_plugin_model_rescue", "label": "Block model-rescue failover plugin",
     "description": "Stops the global model-rescue plugin from switching a failing session to another model.",
     "type": "checkbox", "required": False, "patch": _no_rescue},
    {"id": "pin_hidden_agents_local", "label": "Pin hidden agents to local models",
     "description": "Compaction, title, summary and explore use FM_architect; general uses FM_coder.",
     "type": "checkbox", "required": True, "patch": _local_agents},
    {"id": "register_foreman_local", "label": "Register the foreman-local agent",
     "description": "Adds foreman-local to the config, with the prompt from .opencode/agents/foreman-local.md.",
     "type": "checkbox", "required": True, "patch": _foreman_local},
    {"id": "disable_auto_compaction", "label": "Turn off automatic compaction",
     "description": "Sets compaction.auto to false for ForeManLocal runs. With the global setting "
                    "(auto on, keep 12000 tokens) every session failed at start with "
                    "'Nothing to compact yet' (paired test, 2026-11-26). Context is handled by the compactor service.",
     "type": "checkbox", "required": False, "default": True,
     "patch": lambda: {"compaction": {"auto": False}}},
]
REGISTRY.extend(_PLUGIN_ENTRIES)
BY_ID = {entry["id"]: entry for entry in REGISTRY}


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def effective_values():
    """Defaults, overlaid by the live file. Required overrides are forced on."""
    values = {entry["id"]: bool(entry["required"] or entry.get("default", True)) for entry in REGISTRY}
    defaults = _read_json(DEFAULTS) or {}
    for key, value in (defaults.get("overrides") or {}).items():
        if key in BY_ID and isinstance(value, bool):
            values[key] = value
    live = _read_json(LIVE) or {}
    for key, value in (live.get("overrides") or {}).items():
        if key in BY_ID and isinstance(value, bool):
            values[key] = value
    for entry in REGISTRY:
        if entry["required"]:
            values[entry["id"]] = True
    return values


COMMITTED = ROOT / "opencode.json"


def build(values):
    """Committed opencode.json as the base, with the enabled overrides applied on top.

    OpenCode reads .opencode/opencode.json in place of the committed file, so the generated file must
    carry every agent and provider, not only the overridden ones. Dict patches merge per key; list
    patches are collected across entries and replace the base list (policies, enabled_providers).
    """
    out = _read_json(COMMITTED) or {}
    out = json.loads(json.dumps(out))  # deep copy, never mutate the base
    lists = {}
    for entry in REGISTRY:
        if not values.get(entry["id"]):
            continue
        for key, patch in entry["patch"]().items():
            if isinstance(patch, list):
                lists.setdefault(key, []).extend(patch)
            elif isinstance(patch, dict):
                out.setdefault(key, {}).update(patch)
            else:
                out[key] = patch
    for key, value in lists.items():
        out[key] = value
    return out


def _atomic_write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def write_generated(values):
    text = json.dumps(build(values), indent=2) + "\n"
    json.loads(text)  # refuse to write invalid JSON
    _atomic_write(OUT, text, 0o600)  # may hold the Context7 key: owner-only
    return text


def save_values(new):
    """Validate and store owner choices. Returns (ok, message)."""
    if not isinstance(new, dict):
        return False, "values must be an object"
    for key, value in new.items():
        if key not in BY_ID:
            return False, f"unknown override: {key}"
        if not isinstance(value, bool):
            return False, f"{key} must be true or false"
    for entry in REGISTRY:
        if entry["required"] and new.get(entry["id"]) is False:
            return False, f"{entry['id']} is required and cannot be turned off"
    current = _read_json(LIVE) or {}
    merged = {**(current.get("overrides") or {}), **new}
    _atomic_write(LIVE, json.dumps({"version": 1, "overrides": merged}, indent=2) + "\n", 0o600)
    write_generated(effective_values())
    return True, "saved; applies on the next run"


def describe():
    values = effective_values()
    return [{"id": e["id"], "label": e["label"], "description": e["description"],
             "type": e["type"], "required": e["required"], "value": values[e["id"]]}
            for e in REGISTRY]


def main(argv=None):
    p = argparse.ArgumentParser(prog="apply_overrides.py")
    p.add_argument("--check", action="store_true")
    p.add_argument("--describe", action="store_true")
    args = p.parse_args(argv)
    if args.describe:
        print(json.dumps(describe(), indent=2))
        return 0
    values = effective_values()
    if args.check:
        print(json.dumps(build(values), indent=2))
        return 0
    write_generated(values)
    on = [k for k, v in values.items() if v]
    print(f"wrote {OUT.relative_to(ROOT)} with overrides on: {', '.join(on)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
