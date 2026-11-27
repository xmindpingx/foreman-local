#!/usr/bin/env bash
# Runs the expo-baseline task until 3 runs in a row PASS, or MAX_RUNS runs.
# A run is one scripts/run.sh --auto call (up to 3 attempts inside it). Stops early on exit 3 (lock or model unavailable).
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MAX_RUNS="${MAX_RUNS:-5}"
NEED=3
TASK=expo-baseline
streak() {
  python3 - "$TASK" <<'PY'
import json, sys
from pathlib import Path
task = sys.argv[1]
final = {}  # run folder -> last verdict (the run's result)
order = []
for line in Path("data/jury_verdicts.jsonl").read_text().splitlines() if Path("data/jury_verdicts.jsonl").exists() else []:
    row = json.loads(line)
    if row.get("task") != task or not row.get("run"):
        continue
    if row["run"] not in final:
        order.append(row["run"])
    final[row["run"]] = row["verdict"]
count = 0
for run in reversed(order):
    if final[run] == "PASS":
        count += 1
    else:
        break
print(count)
PY
}
for i in $(seq 1 "$MAX_RUNS"); do
  bash scripts/run.sh --auto "$TASK" 2>&1 | while IFS= read -r line; do echo "$(date +%H:%M:%S) $line"; done
  rc=${PIPESTATUS[0]}
  s=$(streak)
  echo "$(date +%H:%M:%S) run $i exit=$rc streak=$s"
  if [ "$s" -ge "$NEED" ]; then
    echo "BASELINE PASSED: $s runs in a row"
    exit 0
  fi
  if [ "$rc" -eq 3 ]; then
    echo "stopped: lock or model unavailable (exit 3)"
    exit 3
  fi
done
echo "BASELINE NOT REACHED after $MAX_RUNS runs (streak=$(streak))"
exit 1
