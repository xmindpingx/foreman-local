#!/usr/bin/env python3
"""Mistake ledger and known-fixes list for ForeManLocal.

- data/mistakes.jsonl: one row per failed step (model, tool, bad input, error, what worked).
- config/known_fixes.json: fixes keyed by a regex on the error text. A fix is applied only when its
  status is 'verified'. A new fix is 'pending' until a re-run of the failing step passes; only then does
  it become 'verified' (promote). A fix never becomes verified on a claim alone.
"""
import json, os, re, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data" / "mistakes.jsonl"
FIXES = ROOT / "config" / "known_fixes.json"
MAX_RETRIES = 2

def _load_fixes(path=FIXES):
    if not path.exists():
        return {"version": 1, "fixes": []}
    return json.loads(path.read_text(encoding="utf-8"))

def _save_fixes(data, path=FIXES):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)

def record(entry, ledger=LEDGER, now=None):
    """Append one mistake row. Required keys: model, tool, error. Missing optional keys are stored as null."""
    row = {"ts": now if now is not None else time.time(), "model": entry.get("model"), "tool": entry.get("tool"),
           "bad_input": entry.get("bad_input"), "error": entry.get("error", ""), "fix_id": entry.get("fix_id")}
    if not row["error"]:
        raise ValueError("mistake rows need the error text")
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return row

def find_verified_fix(error_text, fixes_data):
    """First verified fix whose pattern matches the error. Pending or manual fixes are never returned."""
    for fx in fixes_data.get("fixes", []):
        if fx.get("status") == "verified" and re.search(fx["pattern"], error_text):
            return fx
    return None

def add_pending(fix, fixes_data):
    """Add a candidate fix as 'pending'. Duplicate ids are refused."""
    if any(f["id"] == fix["id"] for f in fixes_data["fixes"]):
        raise ValueError(f"fix id already exists: {fix['id']}")
    re.compile(fix["pattern"])  # refuse invalid patterns
    entry = {"id": fix["id"], "pattern": fix["pattern"], "correct": fix["correct"],
             "status": "pending", "source": fix.get("source", "manual"), "attempts": 0}
    fixes_data["fixes"].append(entry)
    return entry

def promote(fix_id, rerun_passed, fixes_data):
    """Verify a pending fix only after its failing step passes on a re-run. A failed re-run counts an attempt."""
    fx = next((f for f in fixes_data["fixes"] if f["id"] == fix_id), None)
    if fx is None:
        raise KeyError(fix_id)
    if fx["status"] != "pending":
        raise ValueError(f"only pending fixes can be promoted; {fix_id} is {fx['status']}")
    if rerun_passed:
        fx["status"] = "verified"
    else:
        fx["attempts"] += 1
        if fx["attempts"] >= MAX_RETRIES:
            fx["status"] = "manual"
    return fx

def main(argv):
    if len(argv) >= 2 and argv[1] == "show":
        print(json.dumps(_load_fixes(), indent=2))
        return 0
    print("usage: mistakes.py show", flush=True)
    return 2

if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv))
