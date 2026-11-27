#!/usr/bin/env python3
"""ForeRunLocal jury / verification pipeline.

Runs the task's build -> lint -> test checks and writes a verdict.
On failure, enters the fix loop (max JFIX_ATTEMPTS per issue) and escalates
to cloud only when totally stuck.
"""
import json, os, subprocess, sys, time
from pathlib import Path

PROJECT = Path("/home/dad/projects/ForeManLocal")
TASK = PROJECT / "data" / "task.json"
sys.path.insert(0, str(PROJECT / "scripts"))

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

def resolve_checks(task):
    """Checks come from an explicit 'checks' map, else from task.json build/lint/test keys."""
    if task.get("checks"):
        return dict(task["checks"])
    return {k: task[k] for k in ("build", "lint", "test") if task.get(k)}

def build_verdict(task, results, model, timestamp):
    """Verdict row. PASS only when there are results and every check passed."""
    passed = bool(results) and all(r["ok"] for r in results.values())
    return {
        "task": task.get("task", "unknown"),
        "timestamp": timestamp,
        "model": model,
        "results": results,
        "verdict": "PASS" if passed else "FAIL",
    }

def resolve_model(argv, env):
    """Model under test: --model NAME, else FM_MODEL. None when unknown (never guessed)."""
    if "--model" in argv:
        i = argv.index("--model")
        if i + 1 < len(argv):
            return argv[i + 1].strip() or None
    return (env.get("FM_MODEL") or "").strip() or None

def record_evidence(model, task_name, verdict):
    """Attribute the verdict to the model in data/model_evidence.jsonl. Skipped when model is unknown."""
    if not model:
        return
    import evidence
    evidence.append({"ts": time.time(), "kind": "verdict", "model": model,
                     "task": task_name, "verdict": verdict["verdict"]})

def main() -> int:
    task = load_task()
    model = resolve_model(sys.argv[1:], os.environ)
    steps = resolve_checks(task)
    if not steps:
        print("ERROR: task.json has no checks — jury cannot issue a verdict", file=sys.stderr)
        nochk = build_verdict(task, {}, model, time.strftime("%Y-%m-%dT%H:%M:%S"))
        nochk["error"] = "no checks defined"
        (PROJECT / "data" / "jury_verdicts.jsonl").write_text(json.dumps(nochk) + "\n")
        record_evidence(model, task.get("task"), nochk)
        print("JURY VERDICT: FAIL (no checks defined)")
        return 1
    results = {}
    for name, cmd in steps.items():
        ok, out = run(cmd)
        results[name] = {"ok": ok, "output": out[-2000:]}
        print(f"[{name}] {'PASS' if ok else 'FAIL'} :: {cmd}")

    verdict = build_verdict(task, results, model, time.strftime("%Y-%m-%dT%H:%M:%S"))
    (PROJECT / "data" / "jury_verdicts.jsonl").write_text(
        json.dumps(verdict) + "\n"
    )
    record_evidence(model, task.get("task"), verdict)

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
