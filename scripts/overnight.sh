#!/usr/bin/env bash
# ForeRunLocal overnight foreman: runs opencode --auto on the task, feeds jury results back.
# Usage: ./scripts/overnight.sh <task-slug>
set -euo pipefail
TASK="${1:-demo-task}"
echo "Overnight task: $TASK"
echo "Launch: opencode --auto   (task given as first prompt in session)"
echo "Jury:  python3 scripts/jury.py   (reads data/task.json check commands)"
chmod +x scripts/*.sh scripts/*.py
echo OK
