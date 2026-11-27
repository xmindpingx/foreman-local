#!/usr/bin/env python3
"""Pass/fail check for the architect task: a plan must have the required sections and name every required file.

Usage: check_plan.py <plan.md> <file> [<file> ...]
Exit 0 = PASS, 1 = FAIL (missing section or file). Prints each missing item.
"""
import sys
from pathlib import Path

REQUIRED_SECTIONS = ["## Files", "## Steps", "## Tests"]
PLACEHOLDERS = ["file1", "file2", "...", "<your", "TODO", "<!-- architect"]
MIN_CHARS = 400
BANNED = ["npm install -g", "npm i -g", "npm -g", "yarn global", "npm install --global"]

def missing(plan_text, required_files):
    out = [f"missing section: {s}" for s in REQUIRED_SECTIONS if s not in plan_text]
    out += [f"missing file: {f}" for f in required_files if f not in plan_text]
    out += [f"placeholder text left in plan: {p}" for p in PLACEHOLDERS if p in plan_text]
    out += [f"banned command in plan: {b}" for b in BANNED if b in plan_text]
    if len(plan_text) < MIN_CHARS:
        out.append(f"plan too short: {len(plan_text)} characters, need at least {MIN_CHARS}")
    return out

def main(argv):
    if len(argv) < 2:
        print("usage: check_plan.py <plan.md> <file> [<file> ...]", file=sys.stderr)
        return 2
    plan = Path(argv[1])
    if not plan.exists():
        print(f"FAIL: {plan} does not exist")
        return 1
    problems = missing(plan.read_text(encoding="utf-8"), argv[2:])
    for p in problems:
        print(f"FAIL: {p}")
    if not problems:
        print("PASS")
    return 1 if problems else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
