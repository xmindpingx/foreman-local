#!/usr/bin/env python3
"""Confidence levels for local FM models, computed only from recorded evidence.

Evidence file: data/model_evidence.jsonl (gitignored). One JSON row per event.
Kinds: benchmark (from benchmark.sh), verdict (PASS/FAIL with a task name), tuning and training (owner notes).

Levels (thresholds in config/confidence.default.json):
  none    no evidence recorded
  low     benchmark recorded, no passing verdict for the model
  medium  at least one PASS verdict for the model inside the window
  high    >= high_min_verdicts PASS verdicts across >= high_min_tasks distinct tasks inside the window

Tuning and training rows are shown but do not change the level in this version.

  evidence.py show
  evidence.py record-benchmark MODEL RESULT_JSON
  evidence.py record-verdict MODEL TASK PASS|FAIL
  evidence.py record-note MODEL tuning|training "TEXT"
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "data" / "model_evidence.jsonl"
CONFIG = ROOT / "config" / "confidence.default.json"
NEXT = {
    "none": ["benchmark"],
    "low": ["record_checks", "tune"],
    "medium": ["more_tasks"],
    "high": ["recheck_after_change"],
}
ALWAYS = ["training_plan"]


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def load_rows(path=EVIDENCE):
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


def append(row, path=EVIDENCE):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def confidence(rows, model, cfg, now=None):
    now = time.time() if now is None else now
    window_start = now - cfg["window_days"] * 86400
    mine = [r for r in rows if r.get("model") == model]
    benchmarks = sum(1 for r in mine if r.get("kind") == "benchmark")
    verdicts = [r for r in mine if r.get("kind") == "verdict" and r.get("ts", 0) >= window_start]
    passes = [r for r in verdicts if r.get("verdict") == "PASS"]
    fails = len(verdicts) - len(passes)
    tasks = {r.get("task") for r in passes if r.get("task")}
    tuning = sum(1 for r in mine if r.get("kind") == "tuning")
    training = sum(1 for r in mine if r.get("kind") == "training")
    reasons = []
    if benchmarks == 0 and not verdicts:
        level = "none"
        reasons.append("no benchmark or verdict recorded for this model")
    elif not passes:
        level = "low"
        reasons.append("benchmark recorded; no PASS verdict in the window")
    elif len(passes) >= cfg["high_min_verdicts"] and len(tasks) >= cfg["high_min_tasks"]:
        level = "high"
        reasons.append(f"{len(passes)} PASS verdicts across {len(tasks)} tasks")
    else:
        level = "medium"
        reasons.append(f"{len(passes)} PASS verdict(s) across {len(tasks)} task(s); high needs "
                       f"{cfg['high_min_verdicts']} across {cfg['high_min_tasks']} tasks")
    if training == 0:
        reasons.append("no training recorded")
    return {"model": model, "level": level, "benchmarks": benchmarks, "pass_verdicts": len(passes),
            "fail_verdicts": fails, "tasks": sorted(tasks), "tuning_notes": tuning,
            "training_notes": training, "reasons": reasons,
            "options": NEXT[level] + ALWAYS}


def all_models(rows, cfg, now=None):
    return [confidence(rows, m, cfg, now) for m in cfg["models"]]


def _cli(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    now = time.time()
    if cmd == "show":
        print(json.dumps(all_models(load_rows(), load_config(), now), indent=2))
    elif cmd == "record-benchmark" and len(rest) == 2:
        usage = json.loads(Path(rest[1]).read_text(encoding="utf-8")).get("usage", {})
        append({"ts": now, "kind": "benchmark", "model": rest[0],
                "completion_tokens": int(usage.get("completion_tokens", 0)),
                "total_tokens": int(usage.get("total_tokens", 0))})
    elif cmd == "record-verdict" and len(rest) == 3 and rest[2] in ("PASS", "FAIL"):
        append({"ts": now, "kind": "verdict", "model": rest[0], "task": rest[1], "verdict": rest[2]})
    elif cmd == "record-note" and len(rest) == 3 and rest[1] in ("tuning", "training"):
        append({"ts": now, "kind": rest[1], "model": rest[0], "text": rest[2][:500]})
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
