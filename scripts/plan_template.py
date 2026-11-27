#!/usr/bin/env python3
"""Fixed plan skeleton for an unattended run. The harness writes the Files and Tests sections from the
task spec; the architect only fills the Steps section. This keeps the checker's requirements met by construction.

Usage: plan_template.py <task.json>   (prints the skeleton to stdout)
"""
import json
import sys

FIXED_FILES = ["package.json", "tsconfig.json", "app.json", "server/package.json", "server/test/e2e.sh"]
STEPS_MARKER = "<!-- architect: replace this line with numbered build steps; each step names the files it creates and the command to run after it -->"


def render(task: dict) -> str:
    lines = ["# Build plan", "", "## Files"]
    lines += [f"- `{f}`" for f in FIXED_FILES]
    lines += ["", "## Steps", STEPS_MARKER, "", "## Tests"]
    for name, cmd in (task.get("checks") or {}).items():
        lines.append(f"- **{name}**: `{cmd}`")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: plan_template.py <task.json>", file=sys.stderr)
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        sys.stdout.write(render(json.load(fh)))
