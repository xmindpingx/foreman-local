#!/usr/bin/env python3
"""ForeRunLocal Console web server: serves the wizard UI and /api/state."""
import hmac
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# notify.py sits beside this file; put this directory on the path so the import works however the server starts.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from notify import console_token  # noqa: E402

WEB = Path("/home/dad/projects/ForeManLocal/web")
PROJECT = Path("/home/dad/projects/ForeManLocal")
TASK = PROJECT / "data" / "task.json"
VERDICTS = PROJECT / "data" / "jury_verdicts.jsonl"

OLLAMA = "http://127.0.0.1:11434"
ROOT = Path(__file__).resolve().parent.parent


def ollama_get(path: str):
    try:
        with urllib.request.urlopen(f"{OLLAMA}{path}", timeout=5) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def current_run(task, runs_dir=None):
    """Name of the newest run folder for this task (runs/<task>-<time>), or None."""
    runs_dir = runs_dir or PROJECT / "runs"
    name = (task or {}).get("task")
    if not name or not runs_dir.exists():
        return None
    folders = sorted(d.name for d in runs_dir.iterdir() if d.is_dir() and d.name.startswith(name + "-"))
    return folders[-1] if folders else None


def verdict_for_run(verdict, run):
    """A verdict only shows for the run it came from. A new run starts with no verdict until it has a real PASS or FAIL."""
    if verdict and run and verdict.get("run") != run:
        return None
    return verdict


def api_state():
    tags = ollama_get("/api/tags") or {}
    ps = ollama_get("/api/ps") or {}
    task = None
    if TASK.exists():
        try:
            task = json.loads(TASK.read_text())
        except Exception:
            task = None
    verdict = None
    if VERDICTS.exists():
        lines = VERDICTS.read_text().strip().splitlines()
        if lines:
            try:
                verdict = json.loads(lines[-1])
            except Exception:
                verdict = None
    verdict = verdict_for_run(verdict, current_run(task))
    loaded = ps.get("models") or []
    vram_used = 0.0
    model_name = "--"
    for m in loaded:
        vram_used += m.get("size", 0) / (1024 ** 3)
        model_name = m.get("model", "?")
    return {
        "task": task,
        "verdict": verdict,
        "vram": f"{vram_used:.2f} GiB",
        "vramSub": f"{len(loaded)} model(s) loaded",
        "model": model_name,
        "modelSub": f"{len(loaded)} loaded",
        "models": [m.get("model") for m in loaded],
        "phase": phase_of(task, verdict),
    }


def phase_of(task, verdict):
    if not task or not task.get("task"):
        return {"name": "Idle", "idx": 0, "sub": "Awaiting task"}
    # A verdict only counts for the task it was issued for (a stale verdict from an earlier task must not show).
    if verdict and verdict.get("task") != task.get("task"):
        verdict = None
    if verdict and verdict.get("verdict") == "PASS":
        return {"name": "Done", "idx": 4, "sub": "Jury PASS"}
    if verdict and verdict.get("verdict") == "FAIL":
        return {"name": "FixLoop", "idx": 2, "sub": "Jury FAIL — fixing"}
    if task.get("goal"):
        return {"name": "Architect", "idx": 0, "sub": "Planning"}
    return {"name": "Idle", "idx": 0, "sub": "No task"}


RUN_NAME_RE = re.compile(r"^expo-baseline-[0-9]{8}-[0-9]{4,6}$")
MAX_REPLY_CHARS = 2000


def run_dir_for(name):
    """ROOT/runs/<name> for a valid, existing expo-baseline run name; None otherwise (blocks path traversal)."""
    if not isinstance(name, str) or not RUN_NAME_RE.fullmatch(name):
        return None
    runs = (ROOT / "runs").resolve()
    run = runs / name
    if not run.is_dir() or run.resolve().parent != runs:
        return None
    return run


def read_events(run, limit):
    """Last `limit` parsed events from events.jsonl. A missing file or a bad line is skipped."""
    path = run / "events.jsonl"
    if not path.is_file():
        return []
    tail = deque(maxlen=limit)
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.strip():
                tail.append(line)
    events = []
    for line in tail:
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    return events


def pending_count(run):
    """Files directly in inbox/. The inbox/done/ folder is a directory, so it is not counted."""
    inbox = run / "inbox"
    if not inbox.is_dir():
        return 0
    return sum(1 for p in inbox.iterdir() if p.is_file())


def api_runs(limit=20):
    base = ROOT / "runs"
    if not base.is_dir():
        return []
    found = []
    for d in base.iterdir():
        run = run_dir_for(d.name)
        if run is None:
            continue
        mtime = run.stat().st_mtime
        events_file = run / "events.jsonl"
        if events_file.is_file():
            mtime = max(mtime, events_file.stat().st_mtime)
        found.append((mtime, run))
    found.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "name": run.name,
            "mtime": datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds"),
            "pending": pending_count(run),
            "events": read_events(run, 5),
        }
        for mtime, run in found[:limit]
    ]


def api_events(run_name):
    run = run_dir_for(run_name)
    if run is None:
        return 404, {"error": "unknown run"}
    return 200, {"events": read_events(run, 200)}


def _token_ok(given):
    """True only when `given` equals the console token (constant-time compare). A missing value never matches."""
    if not isinstance(given, str) or not given:
        return False
    return hmac.compare_digest(given.encode("utf-8"), console_token().encode("utf-8"))


def api_health():
    """Runs scripts/health.py (read-only) and returns its JSON. Raises if it fails, so the caller answers 500."""
    out = subprocess.run([sys.executable, str(PROJECT / "scripts" / "health.py")], capture_output=True, text=True, timeout=60)
    if out.returncode != 0 or not out.stdout.strip():
        raise RuntimeError("health.py failed: " + (out.stderr.strip() or "no output")[:300])
    return json.loads(out.stdout)


def handle_reply(run_name, text, token=None):
    if not _token_ok(token):
        return 403, {"error": "forbidden"}
    run = run_dir_for(run_name)
    if run is None:
        return 404, {"error": "unknown run"}
    if not isinstance(text, str) or not text.strip():
        return 400, {"error": "text is required"}
    if len(text) > MAX_REPLY_CHARS:
        return 400, {"error": f"text is longer than {MAX_REPLY_CHARS} characters"}
    inbox = run / "inbox"
    inbox.mkdir(exist_ok=True)
    while True:
        path = inbox / f"{time.time_ns()}.txt"
        try:
            with path.open("x", encoding="utf-8") as fh:
                fh.write(text)
            break
        except FileExistsError:
            continue
    return 200, {"ok": True}


def handle_stop(run_name, token=None):
    if not _token_ok(token):
        return 403, {"error": "forbidden"}
    run = run_dir_for(run_name)
    if run is None:
        return 404, {"error": "unknown run"}
    inbox = run / "inbox"
    inbox.mkdir(exist_ok=True)
    (inbox / "stop").touch()
    return 200, {"ok": True}


_TOKEN_IN_QUERY = re.compile(r"([?&]k=)[^&\s\"]*")


def _redact_token(text):
    """Hide the k= token in a request line before it is logged."""
    return _TOKEN_IN_QUERY.sub(r"\1***", text)


def _first(qs, key):
    values = qs.get(key)
    return values[0] if values else None


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        qs = urllib.parse.parse_qs(url.query)
        if self.path == "/" or self.path == "/index.html":
            self._send(200, (WEB / "index.html").read_text(), "text/html")
        elif self.path == "/style.css":
            self._send(200, (WEB / "style.css").read_text(), "text/css")
        elif self.path == "/app.js":
            self._send(200, (WEB / "app.js").read_text(), "application/javascript")
        elif self.path == "/api/state":
            self._send(200, json.dumps(api_state()))
        elif url.path == "/runs":
            self._send(200, (WEB / "runs.html").read_text().replace("__CONSOLE_TOKEN__", console_token()), "text/html")
        elif url.path == "/api/runs":
            self._send(200, json.dumps(api_runs()))
        elif url.path == "/api/health":
            try:
                self._send(200, json.dumps(api_health()))
            except Exception as exc:
                self._send(500, json.dumps({"error": str(exc)}))
        elif url.path == "/api/events":
            code, body = api_events(_first(qs, "run"))
            self._send(code, json.dumps(body))
        elif url.path == "/api/reply":
            code, body = handle_reply(_first(qs, "run"), _first(qs, "text"), _first(qs, "k"))
            self._send(code, json.dumps(body))
        elif url.path == "/api/stop":
            code, body = handle_stop(_first(qs, "run"), _first(qs, "k"))
            self._send(code, json.dumps(body))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path == "/api/task":
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            task = {
                "task": body.get("task") or "demo-task",
                "goal": body.get("goal") or "",
                "constraints": body.get("constraints") or [],
                "acceptance_criteria": body.get("acceptance_criteria") or [],
                "context_files": body.get("context_files") or [],
                "build": body.get("build") or "",
                "lint": body.get("lint") or "",
                "test": body.get("test") or "",
                "max_fix_attempts": int(body.get("max_fix_attempts") or 3),
                "cloud_escalation": bool(body.get("cloud_escalation", False)),
                "vision_audit": bool(body.get("vision_audit", True)),
                "overnight_autonomy": bool(body.get("overnight_autonomy", True)),
                "target_branch": body.get("target_branch") or "main",
            }
            TASK.parent.mkdir(parents=True, exist_ok=True)
            TASK.write_text(json.dumps(task, indent=2))
            return self._send(200, json.dumps({"ok": True, "task": task}))
        url = urllib.parse.urlsplit(self.path)
        if url.path in ("/api/reply", "/api/stop"):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 64 * 1024:
                return self._send(413, json.dumps({"error": "body too large"}))
            raw = self.rfile.read(n) if n else b""
            try:
                body = json.loads(raw) if raw else {}
            except ValueError:
                return self._send(400, json.dumps({"error": "body must be JSON"}))
            if not isinstance(body, dict):
                return self._send(400, json.dumps({"error": "body must be a JSON object"}))
            qs = urllib.parse.parse_qs(url.query)
            run = body.get("run") or _first(qs, "run")
            token = body["k"] if "k" in body else _first(qs, "k")
            if url.path == "/api/stop":
                code, out = handle_stop(run, token)
            else:
                text = body["text"] if "text" in body else _first(qs, "text")
                code, out = handle_reply(run, text, token)
            return self._send(code, json.dumps(out))
        return self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {_redact_token(fmt % args)}", flush=True)


def main():
    port = 8092
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"ForeRunLocal Console on http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
