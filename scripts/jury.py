#!/usr/bin/env python3
"""ForeRunLocal jury / verification pipeline.

Runs the task's build -> lint -> test checks and writes a verdict.
On failure, enters the fix loop (max JFIX_ATTEMPTS per issue) and escalates
to cloud only when totally stuck.
"""
import json, subprocess, sys, time
from pathlib import Path

PROJECT = Path("/home/dad/projects/ForeManLocal")
TASK = PROJECT / "data" / "task.json"

MAX_FIX_ATTEMPTS = 3

def load_task():
    if not TASK.exists():
        print("ERROR: data/task.json not found — write task spec first", file=sys.stderr)
        sys.exit(2)
    return json.loads(TASK.read_text())

def run(cmd: str) -> tuple[bool, str]:
    try:
        p = subprocess.run(cmd, shell=True, cwd=PROJECT, capture_output=True, text=True, timeout=900)
        return (p.returncode == 0), (p.stdout + p.stderr).strip()
    except Exception as e:
        return False, str(e)

def main() -> int:
    task = load_task()
    steps = task.get("checks") or {}
    if not steps:
        print("ERROR: task.json has no checks — jury cannot issue a verdict", file=sys.stderr)
        (PROJECT / "data" / "jury_verdicts.jsonl").write_text(
            json.dumps({"task": task.get("task"), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "results": {}, "verdict": "FAIL", "error": "no checks defined"}) + "\n"
        )
        print("JURY VERDICT: FAIL (no checks defined)")
        return 1
    results = {}
    for name, cmd in steps.items():
        ok, out = run(cmd)
        results[name] = {"ok": ok, "output": out[-2000:]}
        print(f"[{name}] {'PASS' if ok else 'FAIL'} :: {cmd}")

    verdict = {
        "task": task.get("task", "unknown"),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "results": results,
        "verdict": "PASS" if all(r["ok"] for r in results.values()) else "FAIL",
    }
    (PROJECT / "data" / "jury_verdicts.jsonl").write_text(
        json.dumps(verdict) + "\n"
    )

    if verdict["verdict"] == "PASS":
        print("JURY VERDICT: PASS")
        return 0
    else:
        failed = [k for k, v in results.items() if not v["ok"]]
        print(f"JURY VERDICT: FAIL -> {failed}")
        for k in failed:
            print(f"Fix attempts remaining for {k}: {MAX_FIX_ATTEMPTS}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
