#!/usr/bin/env bash
# ForeManLocal launcher. Holds the shared GPU lock (GOD_MODE/tools/gpu_lock.py) while OpenCode runs.
#   scripts/run.sh                  interactive TUI (pick foreman-local in the UI). The lock holder is this shell's PID.
#   scripts/run.sh --auto [slug]    unattended run in a fresh folder runs/<task>-<time>/.
#                                   Up to 3 attempts; the jury's verdict decides PASS or FAIL, not OpenCode's exit code.
#                                   The slug must match data/task.json, or the run is refused.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
GPU_LOCK_TOOL="${GPU_LOCK_TOOL:-$HOME/projects/GOD_MODE/tools/gpu_lock.py}"

# npm 11 rejects project installs when allow-scripts comes from ~/.npmrc or from npm_config_* variables leaked
# by an npx parent (EALLOWSCRIPTS). Give the agent and the jury a clean npm environment; ~/.npmrc is left untouched.
for v in $(env | grep -i '^npm_' | cut -d= -f1); do unset "$v"; done
export NPM_CONFIG_USERCONFIG=/dev/null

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
  RUN_DIR="$ROOT/runs/${TASK}-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$RUN_DIR/data"
  # The generated OpenCode config travels with the run, so the agent, providers and policies are the same.
  cp -r "$ROOT/.opencode" "$ROOT/opencode.json" "$RUN_DIR/"
  cp "$ROOT/data/task.json" "$RUN_DIR/data/task.json"
  if [ "$HAVE_LOCK" = 1 ]; then
    if ! python3 "$GPU_LOCK_TOOL" acquire --pid "$$" --task "$TASK" --holder ForeManLocal >/dev/null; then
      echo "GPU lock not acquired (another run may hold it); stopping" >&2
      exit 3
    fi
    HOLD_PID="$$"
  fi
  cd "$RUN_DIR"
  MSG="Execute the task in data/task.json. Follow .opencode/agents/foreman-local.md. Do not ask questions."
  for attempt in 1 2 3; do
    echo "attempt $attempt in $RUN_DIR"
    opencode run --auto --archived --agent foreman-local --title "$TASK" "$MSG" \
      > "$RUN_DIR/attempt-$attempt.log" 2>&1 || true
    if python3 "$ROOT/scripts/jury.py" --workdir "$RUN_DIR" --model "$FM_MODEL"; then
      echo "RUN PASS after $attempt attempt(s): $RUN_DIR"
      exit 0
    fi
    MSG="The gates failed. Read data/jury_verdict.json in this folder and fix only the failing gates. Do not change passing work. Do not ask questions."
  done
  echo "RUN FAIL after 3 attempts: $RUN_DIR"
  exit 1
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
