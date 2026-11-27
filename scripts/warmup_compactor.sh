#!/usr/bin/env bash
# Loads the resident compaction model into RAM with keep_alive=-1 so the
# compactor router finds it already loaded (tier=resident) instead of
# falling back to prune right after boot or an Ollama restart.
# Run once at boot via PM2 (see ecosystem config); safe to re-run anytime.
set -euo pipefail

OLLAMA_URL="${FM_COMPACT_URL:-http://127.0.0.1:11435}"
MODEL="${FM_RESIDENT_MODEL:-FM_compact}"
MAX_WAIT=120
INTERVAL=3
waited=0

echo "[warmup] waiting for Ollama at $OLLAMA_URL"
until curl -fs -m 5 "$OLLAMA_URL/api/tags" >/dev/null 2>&1; do
  if [ "$waited" -ge "$MAX_WAIT" ]; then
    echo "[warmup] Ollama not reachable after ${MAX_WAIT}s, giving up" >&2
    exit 1
  fi
  sleep "$INTERVAL"
  waited=$((waited + INTERVAL))
done

echo "[warmup] loading $MODEL resident (keep_alive=-1, num_gpu=0)"
curl -fs -m 120 "$OLLAMA_URL/api/generate" -d "{\"model\":\"$MODEL\",\"prompt\":\"\",\"stream\":false,\"keep_alive\":-1,\"options\":{\"num_gpu\":0}}"
echo
echo "[warmup] done"
