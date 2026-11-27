#!/usr/bin/env python3
"""ForeRunLocal jury / verification pipeline.

Runs the task's build -> lint -> test checks and writes a verdict.
On failure, enters the fix loop (max JFIX_ATTEMPTS per issue) and escalates
to cloud only when totally stuck.
"""
import json
import os, os, subprocess, sys, time
from pathlib import Path

PROJECT = Path("/home/dad/projects/ForeManLocal")
TASK = PROJECT / "data" / "task.json"
sys.path.insert(0, str(PROJECT / "scripts"))

MAX_FIX_ATTEMPTS = 3

def load_task(workdir=PROJECT):
    """The run folder's task.json when present (unattended runs), else the project's."""
    local = Path(workdir) / "data" / "task.json"
    if local.exists():
        return json.loads(local.read_text())
    if not TASK.exists():
        print("ERROR: data/task.json not found — write task spec first", file=sys.stderr)
        sys.exit(2)
    return json.loads(TASK.read_text())

def clip(out: str, head: int = 800, tail: int = 1700) -> str:
    """Keep the start and the end of long output. The first error line is usually at the start (npm prints usage text after it)."""
    if len(out) <= head + tail:
        return out
    return out[:head] + f"\n...[{len(out) - head - tail} characters omitted]...\n" + out[-tail:]

def clean_env(env=None):
    """Gate environment without leaked npm settings.
    npm 11 refuses 'npm ci' when allow-scripts comes from the user config or from npm_config_* variables
    leaked by an npx parent (EALLOWSCRIPTS, seen 2026-11-26). Drop npm_* variables and point npm at an empty user config."""
    base = dict(os.environ if env is None else env)
    out = {k: v for k, v in base.items() if not k.lower().startswith("npm_")}
    out["NPM_CONFIG_USERCONFIG"] = os.devnull
    return out

def run(cmd: str, cwd=PROJECT) -> tuple[bool, str]:
    """Run one gate in cwd (the per-run folder for unattended runs)."""
    try:
        import signal, tempfile
        with tempfile.TemporaryFile() as tf:  # a file, not a pipe: a background process left by the gate cannot hold the read open
            p = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=tf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=clean_env(), start_new_session=True)
            try:
                p.wait(timeout=900)
            finally:
                try:
                    os.killpg(p.pid, signal.SIGKILL)  # stop anything the gate left running
                except Exception:
                    pass
            tf.seek(0)
            return (p.returncode == 0), tf.read().decode("utf-8", "replace").strip()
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

def parse_workdir(argv):
    if "--workdir" in argv:
        i = argv.index("--workdir")
        if i + 1 < len(argv):
            return Path(argv[i + 1]).resolve()
    return PROJECT


def main() -> int:
    argv = sys.argv[1:]
    workdir = parse_workdir(argv)
    task = load_task(workdir)
    model = resolve_model(argv, os.environ)
    steps = resolve_checks(task)
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    results = {}
    if not steps:
        print("ERROR: task has no checks; jury cannot issue a PASS", file=sys.stderr)
    # Gates run in order. After the first failure the rest are marked skipped, so the fix loop
    # sees the real first failure and not noise from gates that could not run.
    failed_earlier = False
    for name, cmd in steps.items():
        if failed_earlier:
            results[name] = {"ok": False, "output": "skipped: an earlier gate failed"}
            print(f"[{name}] SKIPPED")
            continue
        ok, out = run(cmd, cwd=workdir)
        results[name] = {"ok": ok, "output": clip(out)}
        print(f"[{name}] {'PASS' if ok else 'FAIL'} :: {cmd}")
        failed_earlier = not ok

    verdict = build_verdict(task, results, model, now)
    if not steps:
        verdict["error"] = "no checks defined"
    verdict["run"] = workdir.name
    (workdir / "data").mkdir(parents=True, exist_ok=True)
    (workdir / "data" / "jury_verdict.json").write_text(json.dumps(verdict, indent=1))
    with (PROJECT / "data" / "jury_verdicts.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(verdict) + "\n")
    record_evidence(model, task.get("task"), verdict)

    if verdict["verdict"] == "PASS":
        print("JURY VERDICT: PASS")
        return 0
    failed = [k for k, v in results.items() if not v["ok"] and not v["output"].startswith("skipped")]
    print(f"JURY VERDICT: FAIL -> {failed or 'no checks ran'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
