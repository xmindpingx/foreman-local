"""Compaction router. Listens on 127.0.0.1 only.
POST /v1/compact  body: {messages, task_state, gpu_busy_pct, local_only}
  -> {tier, reason, summary}. Tier order and rules live in tiers.py.
GET  /healthz"""
import json
import os
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config, pool, prune, secrets_scan, tiers

DEFAULT_OLLAMA = "http://127.0.0.1:11434"
DEFAULT_COMPACT = "http://127.0.0.1:11435"
BIND = ("127.0.0.1", 11500)
TIMEOUT = 120
MAX_BODY = 2_000_000
SYSTEM = (
    "You compact coding-agent conversation history. Keep file paths, decisions, "
    "constraints, errors and open tasks. Drop chatter and repeated tool output."
)


def _post_json(url, payload, timeout=TIMEOUT, headers=None):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _loaded_models(base):
    """Names Ollama reports as loaded, or None when Ollama cannot be reached."""
    try:
        with urllib.request.urlopen(base + "/api/ps", timeout=5) as resp:
            data = json.loads(resp.read().decode())
    except (OSError, ValueError):
        return None
    return [m.get("name", "") for m in data.get("models", [])]


def _render(messages, limit):
    text = "\n".join(f"[{m.get('role', '?')}] {prune.text_of(m.get('content'))}" for m in messages)
    return text if len(text) <= limit else text[-limit:]


def _ollama_chat(base, model, transcript, resident):
    payload = {"model": model, "stream": False,
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": transcript}],
               "options": {"temperature": 0.1}}
    if resident:
        payload["keep_alive"] = -1
        payload["options"]["num_gpu"] = 0
    return _post_json(base + "/api/chat", payload)["message"]["content"]


def _cloud_chat(entry, transcript, env):
    headers = {}
    if entry.get("key_name"):
        headers["Authorization"] = "Bearer " + env[entry["key_name"]]
    payload = {"model": entry["model"], "temperature": 0.1,
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": transcript}]}
    data = _post_json(entry["base_url"].rstrip("/") + "/chat/completions", payload, headers=headers)
    tokens = (data.get("usage") or {}).get("total_tokens", 0)
    return data["choices"][0]["message"]["content"], int(tokens)


def _log(data_dir, row):
    """Counts and labels only. Never message content."""
    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / "compaction_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def compact(payload, *, ollama=None, compact_url=None, cfg=None, pool_cfg=None, env=None, now=None, data_dir=None):
    if not isinstance(payload, dict):
        raise ValueError("body must be an object")
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages or not all(isinstance(m, dict) for m in messages):
        raise ValueError("messages must be a non-empty list of objects")
    cfg = cfg if cfg is not None else config.load("compaction")
    pool_cfg = pool_cfg if pool_cfg is not None else config.load("cloud_pool")
    env = os.environ if env is None else env
    base = (ollama or env.get("FM_OLLAMA_URL") or DEFAULT_OLLAMA).rstrip("/")
    compact_base = (compact_url or env.get("FM_COMPACT_URL") or DEFAULT_COMPACT).rstrip("/")
    data_dir = Path(data_dir or env.get("FM_DATA_DIR") or config.DATA_DIR)
    task_state = payload.get("task_state", "missing")
    gpu_busy = int(payload.get("gpu_busy_pct", 100))
    local_only = bool(payload.get("local_only", True))
    now = time.time() if now is None else now

    loaded = _loaded_models(base)
    by_base = {} if loaded is None else {n.split(":")[0]: n for n in loaded}
    resident_name = cfg["resident_model"]
    fm_name = next((by_base[m] for m in cfg["fm_models"] if m in by_base), None)
    compact_loaded = _loaded_models(compact_base)
    compact_names = set() if compact_loaded is None else {n.split(":")[0] for n in compact_loaded}
    transcript = _render(messages, cfg["max_transcript_chars"])
    fits = len(transcript) // 4 <= cfg["loaded_fm_ctx_tokens"]
    secrets = secrets_scan.scan_messages(messages)
    usage_path = data_dir / "cloud_usage.jsonl"

    entry = None
    if cfg["cloud_mode"] == "auto" and not local_only and not secrets:
        entry = pool.pick(pool_cfg, rows=pool.read_usage(usage_path), now=now, env=env)

    tier, reason = tiers.choose(
        task_state=task_state, resident_loaded=resident_name in compact_names,
        fm_loaded=fm_name is not None, gpu_busy_pct=gpu_busy, fits_loaded=fits,
        cloud_mode=cfg["cloud_mode"], local_only=local_only, cloud_entry=entry,
        secrets_clean=not secrets, threshold=cfg["gpu_busy_threshold_pct"])

    summary, used = None, tier
    try:
        if tier == "resident":
            summary = _ollama_chat(compact_base, resident_name, transcript, resident=True)
        elif tier == "loaded_fm":
            summary = _ollama_chat(base, fm_name, transcript, resident=False)
        elif tier == "cloud":
            summary, tokens = _cloud_chat(entry, transcript, env)
            pool.record(entry["id"], tokens, path=usage_path, now=now)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        summary = None
        reason = "error_" + tier
        if tier == "cloud":
            pool.record(entry["id"], 0, failed=True, path=usage_path, now=now)
        reason = reason + ":" + type(exc).__name__

    if summary is None:
        used = "prune"
        summary = prune.prune(messages, keep_turns=cfg["prune"]["keep_turns"],
                              max_chars=cfg["prune"]["max_chars"])
    _log(data_dir, {"ts": now, "tier": used, "reason": reason, "messages": len(messages),
                    "chars_in": len(transcript), "chars_out": len(summary), "secret_labels": secrets})
    return {"tier": used, "reason": reason, "summary": summary}


class Handler(BaseHTTPRequestHandler):
    server_version = "fm-compactor"

    def log_message(self, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self._send(200, {"ok": True})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/v1/compact":
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            return self._send(413, {"error": "bad length"})
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        try:
            return self._send(200, compact(payload))
        except ValueError as exc:
            return self._send(400, {"error": str(exc)})


def serve(bind=BIND):
    ThreadingHTTPServer(bind, Handler).serve_forever()


if __name__ == "__main__":
    serve()
