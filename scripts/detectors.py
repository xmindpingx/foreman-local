#!/usr/bin/env python3
"""Behavior detectors for local model runs, and the lessons store.

Detectors (thresholds: config/detectors.default.json):
  fabrication  claims a check passed with no matching output, or cites a repo path that does not exist
  repetition   one line repeated more than repeat_line_max times
  stuck        stuck_turns consecutive turns with no file change or check result

A verdict counts as PASS only when the jury passed AND no detector fired.
Lessons: data/lessons.md, one line per FAIL, loaded first on the next run of the same task.

  detectors.py check TRANSCRIPT.txt TURNS.json    TURNS.json: [{"changed": true|false}, ...]
  detectors.py lesson TASK "TEXT"
  detectors.py lessons TASK
"""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "detectors.default.json"
LESSONS = ROOT / "data" / "lessons.md"
CLAIM = re.compile(r"(?i)\b(tests? (all )?pass(ed|es)?|build (succeeded|passes)|lint (is )?clean|all checks pass)\b")
EVIDENCE = re.compile(r"(?i)(Ran \d+ tests?|\bOK\b|exit(ed)? (with )?(code )?0|\bpassed\b)")
PATH = re.compile(r"(?<![\w/])((?:[\w.\-]+/)+[\w.\-]+\.(?:py|ts|tsx|js|md|json|sh|sql))\b")


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def fabrication(text, root=ROOT):
    flags = []
    if CLAIM.search(text) and not EVIDENCE.search(text):
        flags.append("claims a check passed with no matching output")
    for path in sorted(set(PATH.findall(text))):
        if not (Path(root) / path).exists():
            flags.append(f"cites a path that does not exist: {path}")
    return flags


def repetition(text, cfg):
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) >= cfg["repeat_min_chars"]]
    if not lines:
        return []
    line, count = Counter(lines).most_common(1)[0]
    if count > cfg["repeat_line_max"]:
        return [f"line repeated {count} times: {line[:80]}"]
    return []


def stuck(turns, cfg):
    run = longest = 0
    for turn in turns:
        run = 0 if turn.get("changed") else run + 1
        longest = max(longest, run)
    if longest >= cfg["stuck_turns"]:
        return [f"{longest} consecutive turns with no file change or check result"]
    return []


def check(text, turns, cfg=None, root=ROOT):
    cfg = cfg or load_config()
    return fabrication(text, root) + repetition(text, cfg) + stuck(turns, cfg)


def verdict_counts(jury_passed, flags):
    return "PASS" if jury_passed and not flags else "FAIL"


def add_lesson(task, text, path=LESSONS):
    path.parent.mkdir(parents=True, exist_ok=True)
    line = f"- {time.strftime('%Y-%m-%d %H:%M')} [{task}] {text.strip()[:300]}"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def lessons_for(task, cfg=None, path=LESSONS):
    cfg = cfg or load_config()
    if not path.is_file():
        return []
    rows = [l for l in path.read_text(encoding="utf-8").splitlines() if f"[{task}]" in l]
    return rows[-cfg["lessons_per_task"]:]


def _cli(argv):
    if len(argv) == 3 and argv[0] == "check":
        text = Path(argv[1]).read_text(encoding="utf-8")
        turns = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        flags = check(text, turns)
        print(json.dumps({"flags": flags, "clean": not flags}, indent=2))
        return 0 if not flags else 1
    if len(argv) == 3 and argv[0] == "lesson":
        add_lesson(argv[1], argv[2])
        return 0
    if len(argv) == 2 and argv[0] == "lessons":
        print("\n".join(lessons_for(argv[1])))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
