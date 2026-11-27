#!/usr/bin/env python3
"""ForeRunLocal Console web server: serves the wizard UI and /api/state."""
import json
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path("/home/dad/projects/ForeManLocal/web")
PROJECT = Path("/home/dad/projects/ForeManLocal")
TASK = PROJECT / "data" / "task.json"
VERDICTS = PROJECT / "data" / "jury_verdicts.jsonl"

OLLAMA = "http://127.0.0.1:11434"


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


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._send(200, (WEB / "index.html").read_text(), "text/html")
        elif self.path == "/style.css":
            self._send(200, (WEB / "style.css").read_text(), "text/css")
        elif self.path == "/app.js":
            self._send(200, (WEB / "app.js").read_text(), "application/javascript")
        elif self.path == "/api/state":
            self._send(200, json.dumps(api_state()))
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
        return self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}", flush=True)


def main():
    port = 8092
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"ForeRunLocal Console on http://127.0.0.1:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
