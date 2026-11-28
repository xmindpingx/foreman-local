#!/usr/bin/env python3
"""Print the task spec that every model prompt must see: goal, feature logic, add-ons, constraints,
acceptance criteria and context files. Read by run.sh brain_prompt, so no prompt depends on the model
choosing to open data/task.json.

  spec_brief.py <task.json> [run-dir]

Always prints a SPEC block (with "(none)" for empty parts), so the prompt shape never changes.
"""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def addon_line(task_path: str) -> str:
    try:
        out = subprocess.run([sys.executable, str(HERE / "addons.py"), "--brief", task_path],
                             capture_output=True, text=True, timeout=30)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def build(task: dict, task_path: str, run_dir: pathlib.Path | None) -> str:
    def items(key):
        value = task.get(key) or []
        if isinstance(value, str):
            value = [value]
        return [str(v).strip() for v in value if str(v).strip()]

    parts = ["SPEC (the user's wizard choices; build exactly these):"]
    parts.append("Goal: " + (str(task.get("goal") or "").strip() or "(none)"))
    feature = str(task.get("feature_logic") or "").strip()
    parts.append("Feature logic: " + (feature or "(none)"))
    addons = addon_line(task_path)
    parts.append("Add-ons: " + (addons or "(none)"))
    if run_dir is not None:
        plan = run_dir / "data" / "feature-plan.md"
        if plan.exists() and plan.stat().st_size > 0:
            parts.append("Feature plan (from the wizard's planner):\n" + plan.read_text(errors="replace")[:6000])
    for label, key in (("Constraints", "constraints"), ("Acceptance criteria", "acceptance_criteria"),
                       ("Context files", "context_files")):
        got = items(key)
        parts.append(label + ":\n" + ("\n".join("- " + g for g in got) if got else "(none)"))
    return "\n".join(parts)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    task_path = args[0]
    run_dir = pathlib.Path(args[1]) if len(args) > 1 else None
    try:
        task = json.load(open(task_path))
    except (OSError, ValueError):
        task = {}
    print(build(task, task_path, run_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
