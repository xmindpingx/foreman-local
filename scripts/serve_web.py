#!/usr/bin/env python3
"""ForeRunLocal Console web server: serves the wizard UI and /api/state."""
import hmac
import json
import re
import subprocess
import sys
import threading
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
import wizard_flow  # noqa: E402

WEB = Path("/home/dad/projects/ForeManLocal/web")

# Starter boilerplates. Only BOILERPLATE_OPTIONS are offered in the wizard; the rest stay here until a run succeeds.
STARTERS = {
    "expo-default": {"label": "Expo default template (official; Expo Router; no login, no database)", "providers": {}},
    "expo-sqlite-starter-template": {"label": "Expo SQLite starter (to-do list in an on-device SQLite table; expo-sqlite)", "providers": {}},
    "rnr-starter": {"label": "rnr-starter (README claims 50+ UI components)",
                    "providers": {"styling": ["nativewind"], "forms": ["react-hook-form-zod"]}},
    "obytes": {"label": "Obytes Starter (auth store, React Query, Maestro)",
               "providers": {"styling": ["uniwind"], "forms": ["tanstack-form-zod"]}},
    "expo-agent-templates": {"label": "expo/agent-templates (official, agent rules)", "providers": {}},
    "ignite": {"label": "Ignite (CLI generators, MMKV)",
               "providers": {"navigation": ["react-navigation", "expo-router"]}},
    "create-expo-stack": {"label": "Create Expo Stack (npx rn-new)",
                          "providers": {"auth": ["supabase", "firebase"], "styling": ["nativewind", "tamagui"]}},
    "create-t3-turbo": {"label": "Create T3 Turbo (Next.js + Expo monorepo)",
                        "providers": {"auth": ["better-auth"], "orm": ["drizzle"]}},
    "expo-local-first": {"label": "Expo Local First / NativeLaunch (sync, paywalls)",
                         "providers": {"payments": ["revenuecat"]}},
    "craft-rn": {"label": "Craft React Native (copy-paste screens)", "providers": {}},
}
BOILERPLATE_OPTIONS = ("expo-default", "expo-sqlite-starter-template")
DEFAULT_BOILERPLATE = "expo-default"


def normalize_providers(starter, value) -> dict:
    """Provider choice per group for a starter; the first option when not given; ValueError when unknown."""
    groups = STARTERS[starter]["providers"]
    value = value or {}
    unknown = [g for g in value if g not in groups]
    if unknown:
        raise ValueError(f"unknown provider group for {starter}: " + ", ".join(unknown))
    chosen = {}
    for group, options in groups.items():
        allowed = wizard_flow.compatible_options(groups, group, chosen)
        pick = value.get(group) or (allowed[0] if allowed else options[0])
        if pick not in options:
            raise ValueError(f"not an allowed {group} provider: {pick}")
        if pick not in allowed:
            raise ValueError(f"{pick} ({group}) cannot be used with a provider already chosen")
        chosen[group] = pick
    wizard_flow.check_providers(groups, chosen)
    return chosen


def normalize_boilerplate(value) -> str:
    """Return the chosen starter, the default when none is given, or raise ValueError for an unknown one."""
    if not value:
        return DEFAULT_BOILERPLATE
    if value not in BOILERPLATE_OPTIONS:
        raise ValueError(f"unknown boilerplate: {value}")
    return value


SKILLS_DIR = Path("/home/dad/projects/ForeManLocal/skills")
SKILL_DEFAULTS = Path("/home/dad/projects/ForeManLocal/config/skill-defaults.json")
# G9 is the browser smoke gate (the brain calls it G7). G7_* is taken by the server tests in run.sh,
# which routes G7_* to the server recipe, so the browser gate uses G9_browser_smoke. It runs last: it needs G3's dist.
GATE_OPTIONS = ("G1_install_app", "G3_web_bundle", "G6_app_tests", "G9_browser_smoke")
GATE_COMMANDS = {
    "G1_install_app": "npm ci",
    "G3_web_bundle": "npx expo export --platform web",
    "G6_app_tests": "npx jest",
    "G9_browser_smoke": "python3 /home/dad/projects/ForeManLocal/scripts/gate_browser_smoke.py dist --shots shots",
}
# Server gates stay in code for later. They need a backend, login and SQLite, which the hello-world does not use.
LATER_GATE_COMMANDS = {
    "G1_install_server": "cd server && npm ci",
    "G7_server_tests": 'ls server/test/*.test.js > /dev/null && node --test "server/test/*.test.js"',
    "G8_e2e": "bash server/test/e2e.sh",
}


def checks_for(gates, server=False) -> dict:
    """The checks map run.sh reads from task.json: each chosen gate's command, in wizard order."""
    chosen = set(gates)
    if "G9_browser_smoke" in chosen:
        chosen.add("G3_web_bundle")  # the smoke gate serves the dist that G3 exports, so G3 must run first
    checks = {g: GATE_COMMANDS[g] for g in GATE_OPTIONS if g in chosen}
    if server:
        checks.update(LATER_GATE_COMMANDS)  # the server gates run only when the wizard chose a server
    return checks
MODEL_OPTIONS = ("FM_architect", "FM_coder", "FM_qwen3", "FM_qwen3_ablit")
CONTEXT_OPTIONS = (8192, 16384, 24576, 32768)


def normalize_choice(value, options, default):
    """Return value if it is one of options, the default when empty, else raise ValueError."""
    if value in (None, ""):
        return default
    if value not in options:
        raise ValueError(f"not an allowed choice: {value}")
    return value


def normalize_int(value, lo: int, hi: int, default: int) -> int:
    """Return an integer within lo..hi, the default when empty, else raise ValueError."""
    if value in (None, ""):
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"not a number: {value}")
    if not lo <= n <= hi:
        raise ValueError(f"{n} is outside {lo}-{hi}")
    return n


def list_skills(skills_dir=None) -> list:
    """Names of the skill folders (each holding a SKILL.md)."""
    d = Path(skills_dir) if skills_dir else SKILLS_DIR
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if (p / "SKILL.md").is_file())


def load_skill_defaults(path=None) -> list:
    """Default skill selection from config; empty until a successful run sets it."""
    p = Path(path) if path else SKILL_DEFAULTS
    if not p.is_file():
        return []
    return list(json.loads(p.read_text(encoding="utf-8")).get("skills", []))


def normalize_skills(value, available, defaults) -> list:
    """Explicit list must name existing skills. When absent, use the defaults that still exist."""
    if value is None:
        return [s for s in defaults if s in available]
    chosen = list(value)
    unknown = [s for s in chosen if s not in available]
    if unknown:
        raise ValueError("unknown skills: " + ", ".join(unknown))
    return chosen


def normalize_gates(value) -> list:
    """All gates when absent; otherwise a non-empty list of known gates."""
    if value is None:
        return list(GATE_OPTIONS)
    chosen = list(value)
    if not chosen:
        raise ValueError("pick at least one gate")
    unknown = [g for g in chosen if g not in GATE_OPTIONS]
    if unknown:
        raise ValueError("unknown gates: " + ", ".join(unknown))
    return chosen
PROJECT = Path("/home/dad/projects/ForeManLocal")
def addons_from_body(body) -> list:
    """The add-ons the wizard checked, in fixed order (raises ValueError for anything unknown)."""
    import addons
    return addons.normalize_addons((body or {}).get("addons"))


def task_identity(body) -> dict:
    """The wizard's app name, and the slug made from it (raises ValueError when the name is missing)."""
    import app_identity
    return app_identity.identity((body or {}).get("app_name"))


def harness_options(body) -> dict:
    """Harness switches the wizard controls. The fallback is off unless asked for; the decision log is on unless turned off."""
    return {"harness_fallback": bool(body.get("harness_fallback", False)),
            "decision_log": bool(body.get("decision_log", True)),
            "search_fallback_starter": bool(body.get("search_fallback_starter", False))}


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
    import app_identity
    name = app_identity.run_prefix(task or {})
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


RUN_NAME = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def run_active() -> bool:
    # True when a harness run.sh process is already running.
    out = subprocess.run(["pgrep", "-f", "scripts/run.sh --auto"], capture_output=True, text=True)
    return out.returncode == 0 and bool(out.stdout.strip())


def start_run(task_name: str) -> dict:
    # Starts scripts/run.sh --auto for the saved task, detached, with its output in runs/.
    if not RUN_NAME.match(task_name):
        return {"started": False, "reason": "task name has characters run.sh cannot take"}
    if run_active():
        return {"started": False, "reason": "a run is already active"}
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = PROJECT / "runs" / f"wizard-{task_name}-{stamp}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as out:
        proc = subprocess.Popen(
            ["bash", str(PROJECT / "scripts" / "run.sh"), "--auto", task_name],
            cwd=str(PROJECT), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    return {"started": True, "pid": proc.pid, "log": str(log)}


def start_run_after(plan_proc, task_name: str) -> None:
    # The feature plan must finish first, so the agent can read data/feature-plan.md.
    plan_proc.wait()
    start_run(task_name)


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
        elif url.path == "/api/wizard-flow":
            self._send(200, json.dumps(wizard_flow.FLOW))
        elif url.path == "/runs":
            self._send(200, (WEB / "runs.html").read_text().replace("__CONSOLE_TOKEN__", console_token()), "text/html")
        elif url.path == "/api/runs":
            self._send(200, json.dumps(api_runs()))
        elif url.path == "/api/skills":
            self._send(200, json.dumps({"skills": list_skills(), "defaults": load_skill_defaults(), "starters": [{"id": k, "label": v["label"], "providers": v["providers"]} for k, v in STARTERS.items() if k in BOILERPLATE_OPTIONS], "excludes": [[list(a), list(b)] for a, b in wizard_flow.PROVIDER_EXCLUDES], "gates": list(GATE_OPTIONS), "models": list(MODEL_OPTIONS), "contexts": list(CONTEXT_OPTIONS)}))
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
            try:
                boilerplate = normalize_boilerplate(body.get("boilerplate"))
                providers = normalize_providers(boilerplate, body.get("boilerplate_providers"))
                architect = normalize_choice(body.get("architect_model"), MODEL_OPTIONS, "FM_architect")
                coder = normalize_choice(body.get("coder_model"), MODEL_OPTIONS, "FM_coder")
                context = normalize_int(body.get("context_size"), 8192, 32768, 24576)
                if context not in CONTEXT_OPTIONS:
                    raise ValueError(f"not an allowed context size: {context}")
                tries = normalize_int(body.get("gate_tries"), 1, 5, 3)
                offtrack = normalize_int(body.get("offtrack_secs"), 1, 60, 5)
                gates = normalize_gates(body.get("gates"))
                skills = normalize_skills(body.get("skills"), list_skills(), load_skill_defaults())
                ident = task_identity(body)
                addons_chosen = addons_from_body(body)
                flow = wizard_flow.derive(body)
            except ValueError as e:
                return self._send(400, json.dumps({"ok": False, "error": str(e)}))
            task = {
                "boilerplate": boilerplate,
                "boilerplate_providers": providers,
                "self_document": bool(body.get("self_document", False)),
                "architect_model": architect,
                "coder_model": coder,
                "context_size": context,
                "gate_tries": tries,
                "offtrack_secs": offtrack,
                "gates": gates,
                "checks": checks_for(gates, server=flow["runtime"] == "server"),
                "skills": skills,
                **ident,
                "addons": addons_chosen,
                "feature_choices": wizard_flow.feature_choices(body),
                "runtime": flow["runtime"],
                "server_needs": flow["server_needs"],
                "server_tier": flow["server_tier"],
                "scores": flow["scores"],
                "task": body.get("task") or "demo-task",
                "goal": body.get("goal") or "",
                "feature_logic": str(body.get("feature_logic") or "").strip()[:4000],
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
                **harness_options(body),
            }
            TASK.parent.mkdir(parents=True, exist_ok=True)
            TASK.write_text(json.dumps(task, indent=2))
            run = None
            if task["feature_logic"]:
                # gemini-relay plans the feature logic first; the run starts once that plan is written.
                plan = subprocess.Popen([sys.executable, str(PROJECT / "scripts" / "feature_plan.py"), str(TASK)],
                                        start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                threading.Thread(target=start_run_after, args=(plan, task["task"]), daemon=True).start()
                run = {"started": "after feature plan"}
            else:
                run = start_run(task["task"])
            return self._send(200, json.dumps({"ok": True, "task": task, "run": run}))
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
