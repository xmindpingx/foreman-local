"""Zero-billing cloud pool selection. An entry is used only when enabled, has a model id, has its key present (if it needs one), is not cooling down after a failure, and is under its daily request and token caps."""
import json
import os
import time

from . import config

USAGE_PATH = config.DATA_DIR / "cloud_usage.jsonl"
DAY_SECONDS = 86400


def read_usage(path=USAGE_PATH):
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def record(entry_id, tokens, failed=False, path=USAGE_PATH, now=None):
    """Append one usage row. Holds ids and counts only, never prompt or response content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"ts": time.time() if now is None else now, "id": entry_id,
           "tokens": int(tokens), "failed": bool(failed)}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def _today_totals(rows, entry_id, now):
    day_start = now - (now % DAY_SECONDS)
    reqs = toks = 0
    for row in rows:
        if row.get("id") == entry_id and row.get("ts", 0) >= day_start:
            reqs += 1
            toks += row.get("tokens", 0)
    return reqs, toks


def _last_failure(rows, entry_id):
    times = [r["ts"] for r in rows if r.get("id") == entry_id and r.get("failed")]
    return max(times) if times else None


def pick(cfg, rows=None, now=None, env=None):
    """Return the first eligible pool entry, or None. None means the caller must fall through to prune."""
    now = time.time() if now is None else now
    env = os.environ if env is None else env
    rows = read_usage() if rows is None else rows
    for entry in cfg.get("models", []):
        if not entry.get("enabled") or not entry.get("model"):
            continue
        key_name = entry.get("key_name")
        if key_name and not env.get(key_name):
            continue
        failed_at = _last_failure(rows, entry["id"])
        if failed_at is not None and now - failed_at < entry.get("cooldown_minutes", 15) * 60:
            continue
        reqs, toks = _today_totals(rows, entry["id"], now)
        if reqs >= entry.get("daily_requests", 0) or toks >= entry.get("daily_tokens", 0):
            continue
        return entry
    return None
