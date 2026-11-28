#!/usr/bin/env python3
"""Run events and push notifications for ForeManLocal (pure stdlib).

Each event() call appends one JSON line to <run_dir>/events.jsonl. When the
level is "warn", "error" or "done" and a topic is configured, the event is also
pushed to ntfy, with action buttons that call the local console.

Console token: every action URL carries k=<token>, the shared secret in
~/.config/foremanlocal/console.token (created on first use, mode 0600). The console
refuses /api/reply and /api/stop without it.

Config file (optional): ~/.config/foremanlocal/notify.json
    {
      "topic": "my-private-topic",         required for any network send
      "server": "https://ntfy.sh",         optional, this is the default
      "console": "http://127.0.0.1:8092"  optional, this is the default
    }

Nothing is sent without a "topic". With no config file, or no topic, events are
still written to events.jsonl and send() returns False with no network call.

CLI (always exits 0):
    python3 scripts/notify.py event <run_dir> <kind> <level> <message...>
"""

import base64
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_SERVER = "https://ntfy.sh"
DEFAULT_CONSOLE = "http://127.0.0.1:8092"
PUSH_LEVELS = ("warn", "error", "done")
PUSH_PRIORITY = {"error": "high", "warn": "default", "done": "default"}
PUSH_TAGS = {"error": ("x",), "warn": ("warning",), "done": ("white_check_mark",)}
MAX_ACTIONS = 3  # ntfy shows at most three action buttons
MAX_BODY_CHARS = 3000
TIMEOUT_S = 10


def config_path():
    return Path.home() / ".config" / "foremanlocal" / "notify.json"


def token_path():
    return Path.home() / ".config" / "foremanlocal" / "console.token"


def console_token():
    """Shared secret for the console's /api/reply and /api/stop. Read from console.token, or
    created on first use as 32 random bytes in hex with mode 0600. Never printed or logged."""
    path = token_path()
    try:
        token = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        token = ""
    if token:
        return token
    path.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(token + "\n")
    os.chmod(path, 0o600)
    return token


def load_config():
    """Merged config. A missing or unreadable file gives the defaults, with no topic."""
    cfg = {"server": DEFAULT_SERVER, "console": DEFAULT_CONSOLE}
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if v is not None})
    except Exception:
        pass
    return cfg


def _topic(cfg):
    topic = cfg.get("topic")
    if isinstance(topic, str) and topic.strip():
        return topic.strip()
    return None


def suggestions_for(kind, run_name):
    """(label, text) pairs for action buttons. text None means stop the run.
    run_name is accepted for callers that pass it along; the list does not depend on it."""
    if kind == "gate_failed":
        return [
            ("Retry with gate hint", "Retry the failing gate using the gate hint"),
            ("Skip this gate", "Skip this gate and continue with the next one"),
            ("Stop run", None),
        ]
    if kind == "run_finished_fail":
        return [
            ("Resume failed gates", "Resume failed gates with the new logic"),
            ("Stop", None),
        ]
    return []


def _clean_label(label):
    # ntfy action fields are comma and semicolon separated, so neither may appear in a label.
    return " ".join(str(label).replace(",", " ").replace(";", " ").split())


def action_url(console, run_name, text, token=None):
    """Action URL for one suggestion. Every console action carries the shared token as k=."""
    token = console_token() if token is None else token
    run = urllib.parse.quote(run_name, safe="")
    key = urllib.parse.quote(token, safe="")
    if text is None:
        return f"{console}/api/stop?run={run}&k={key}"
    return f"{console}/api/reply?run={run}&text={urllib.parse.quote(text, safe='')}&k={key}"


def actions_for(suggestions, run_name, console):
    """ntfy Actions header items, one per (label, text) pair, capped at MAX_ACTIONS."""
    items = []
    for label, text in list(suggestions)[:MAX_ACTIONS]:
        items.append(f"http, {_clean_label(label)}, {action_url(console, run_name, text)}")
    return items


def _header(value):
    """urllib sends header values as latin-1, so anything non-ASCII is RFC 2047 encoded."""
    text = " ".join(str(value).split())
    if text.isascii():
        return text
    return "=?UTF-8?B?" + base64.b64encode(text.encode("utf-8")).decode("ascii") + "?="


def send(title, message, priority="default", tags=(), actions=()):
    """POST one notification to the configured ntfy topic. Returns True on a 2xx reply.
    Returns False with no network call when no topic is configured. Never raises.
    actions: ntfy action strings, as built by actions_for()."""
    try:
        cfg = load_config()
        topic = _topic(cfg)
        if topic is None:
            return False
        url = f"{str(cfg['server']).rstrip('/')}/{urllib.parse.quote(topic, safe='')}"
        headers = {"Title": _header(title), "Priority": str(priority)}
        tag_list = [str(t).replace(",", " ").strip() for t in tags if str(t).strip()]
        if tag_list:
            headers["Tags"] = ",".join(tag_list)
        action_list = [str(a) for a in actions if str(a).strip()]
        if action_list:
            headers["Actions"] = "; ".join(action_list)
        body = str(message)[:MAX_BODY_CHARS].encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def event(run_dir, kind, message, level="info", suggestions=None):
    """Append one event line to <run_dir>/events.jsonl. For warn, error or done, also push
    it when a topic is configured. Returns True when the line was written. Never raises.

    suggestions: optional (label, text) pairs or {"label", "text"} dicts. When omitted,
    suggestions_for(kind, run_name) supplies them. They are stored on the event line so
    the web console can show them."""
    try:
        run_dir = Path(run_dir)
        run_name = run_dir.name
        if suggestions is None:
            suggestions = suggestions_for(kind, run_name)
        pairs = []
        for item in suggestions:
            if isinstance(item, dict):
                label, text = item.get("label", ""), item.get("text")
            else:
                label, text = item
            pairs.append((str(label), None if text is None else str(text)))
        record = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "kind": kind,
            "level": level,
            "message": message,
        }
        if pairs:
            record["suggestions"] = [{"label": label, "text": text} for label, text in pairs]
        with (run_dir / "events.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        return False
    if level in PUSH_LEVELS:
        try:
            cfg = load_config()
            if _topic(cfg) is not None:
                send(
                    title=f"{run_name}: {kind}",
                    message=str(message),
                    priority=PUSH_PRIORITY[level],
                    tags=PUSH_TAGS[level],
                    actions=actions_for(pairs, run_name, str(cfg["console"]).rstrip("/")),
                )
        except Exception:
            pass
    return True


def main(argv):
    if len(argv) >= 5 and argv[1] == "event":
        event(argv[2], argv[3], " ".join(argv[5:]), level=argv[4])
    else:
        print("usage: notify.py event <run_dir> <kind> <level> <message...>", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except Exception:
        sys.exit(0)
