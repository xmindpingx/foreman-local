#!/usr/bin/env bash
# ForeManLocal launcher. Holds the shared GPU lock (GOD_MODE/tools/gpu_lock.py) while OpenCode runs.
#   scripts/run.sh                  interactive TUI (default agent; pick foreman-local in the UI). The lock holder is this shell's PID, because
#                                   a backgrounded TUI cannot read the terminal.
#   scripts/run.sh --auto [slug]    unattended run. The lock holder is the opencode PID.
#                                   The slug must match data/task.json, or the run is refused.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
GPU_LOCK_TOOL="${GPU_LOCK_TOOL:-$HOME/projects/GOD_MODE/tools/gpu_lock.py}"

MODE=interactive
SLUG=""
if [ "${1:-}" = "--auto" ]; then
  MODE=auto
  SLUG="${2:-}"
fi

TASK="$(python3 -c 'import json; print(json.load(open("data/task.json"))["task"])')"
if [ -n "$SLUG" ] && [ "$SLUG" != "$TASK" ]; then
  echo "task '$SLUG' does not match data/task.json ('$TASK'); refusing to run" >&2
  exit 2
fi

python3 scripts/apply_overrides.py
# The jury judges the coder phase's output, so verdicts are attributed to the model of the
# 'general' agent (the coder), read from the generated OpenCode config.
FM_MODEL="$(python3 -c 'import json; print(json.load(open(".opencode/opencode.json"))["agents"]["general"]["model"].split("/", 1)[-1])')"
export FM_MODEL
echo "jury verdicts attributed to: $FM_MODEL"
# The background OpenCode service caches config; reload so the regenerated file takes effect.
opencode reload >/dev/null 2>&1 || echo "warning: opencode reload failed; config may be stale" >&2
if [ "$MODE" = auto ]; then
  if ! python3 scripts/fallback.py check > /tmp/fm_fallback.json; then
    echo "local model unavailable; run stopped (see /tmp/fm_fallback.json)" >&2
    cat /tmp/fm_fallback.json >&2
    exit 3
  fi
fi

HAVE_LOCK=0
if [ -f "$GPU_LOCK_TOOL" ]; then
  HAVE_LOCK=1
else
  echo "warning: $GPU_LOCK_TOOL not found; running without the GPU lock" >&2
fi

HOLD_PID=""
release() {
  if [ "$HAVE_LOCK" = 1 ] && [ -n "$HOLD_PID" ]; then
    python3 "$GPU_LOCK_TOOL" release --pid "$HOLD_PID" >/dev/null 2>&1 || true
  fi
}
trap release EXIT

if [ "$MODE" = auto ]; then
  CHILD_PROMPT="Execute the task in data/task.json. Follow .opencode/agents/foreman-local.md."
  opencode run --auto --archived --agent foreman-local --title "$TASK" "$CHILD_PROMPT" &
  CHILD=$!
  trap 'kill -TERM "$CHILD" 2>/dev/null || true' INT TERM
  if [ "$HAVE_LOCK" = 1 ]; then
    if ! python3 "$GPU_LOCK_TOOL" acquire --pid "$CHILD" --task "$TASK" --holder ForeManLocal >/dev/null; then
      echo "GPU lock not acquired (another run may hold it); stopping" >&2
      kill -TERM "$CHILD" 2>/dev/null || true
      wait "$CHILD" 2>/dev/null || true
      exit 3
    fi
    HOLD_PID="$CHILD"
  fi
  set +e
  wait "$CHILD"
  RC=$?
  set -e
  exit "$RC"
else
  if [ "$HAVE_LOCK" = 1 ]; then
    if ! python3 "$GPU_LOCK_TOOL" acquire --pid "$$" --task "$TASK" --holder ForeManLocal-TUI >/dev/null; then
      echo "GPU lock not acquired (another run may hold it); stopping" >&2
      exit 3
    fi
    HOLD_PID="$$"
  fi
  # The TUI has no --agent flag in this OpenCode version (v2.4.1); select foreman-local in the UI.
  opencode
fi
