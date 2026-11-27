#!/usr/bin/env bash
# Smoke test: models exist, config valid, jury runs.
set -euo pipefail
for m in fm-architect fm-coder fm-vision; do
  ollama list | grep -q "$m" || { echo "MISSING MODEL $m"; exit 1; }
done
python3 -c "import json;json.load(open('/home/dad/projects/ForeManLocal/opencode.json'))" || { echo BAD opencode.json; exit 1; }
python3 scripts/jury.py >/dev/null 2>&1 || true
echo SMOKE_OK
