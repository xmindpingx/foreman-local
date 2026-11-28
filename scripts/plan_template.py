#!/usr/bin/env python3
"""Fixed plan skeleton for an unattended run. The harness writes the Files and Tests sections from the task
spec. The architect writes only the numbered steps (data/steps.md); the harness puts them into the Steps section.

Usage: plan_template.py <task.json> [steps.md]   (prints the plan to stdout)
"""
import json
import sys
from pathlib import Path

BASE_FILES = ["package.json", "tsconfig.json", "app.json"]
SERVER_FILES = ["server/package.json", "server/test/e2e.sh"]
SERVER_CHECKS = ("G1_install_server", "G7_server_tests", "G8_e2e")
FIXED_FILES = BASE_FILES + SERVER_FILES
STEPS_MARKER = "<!-- architect: replace this line with numbered build steps -->"


def files_for(task: dict) -> list:
    """The app files every plan names; the server files only when a server gate is chosen."""
    checks = task.get("checks") or {}
    return BASE_FILES + (SERVER_FILES if any(k in checks for k in SERVER_CHECKS) else [])


def render(task: dict, steps: str | None = None) -> str:
    body = steps.strip() if steps and steps.strip() else STEPS_MARKER
    lines = ["# Build plan", "", "## Files"]
    lines += [f"- `{f}`" for f in files_for(task)]
    lines += ["", "## Steps", body, "", "## Tests"]
    for name, cmd in (task.get("checks") or {}).items():
        lines.append(f"- **{name}**: `{cmd}`")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print("usage: plan_template.py <task.json> [steps.md]", file=sys.stderr)
        sys.exit(2)
    task = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    steps = Path(sys.argv[2]).read_text(encoding="utf-8") if len(sys.argv) == 3 and Path(sys.argv[2]).exists() else None
    sys.stdout.write(render(task, steps))
