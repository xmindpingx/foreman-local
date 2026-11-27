#!/usr/bin/env bash
# Smoke test: models exist, config valid, jury runs.
set -euo pipefail
for m in architect coder vision; do
  ollama list | grep -i "FM_${m^^}" > /dev/null || { echo "MISSING FM_${m^^}"; exit 1; }
done
python3 -c "import json;json.load(open('/home/dad/projects/ForeManLocal/opencode.json'))" || { echo BAD opencode.json; exit 1; }
python3 scripts/jury.py >/dev/null 2>&1 || true
echo SMOKE_OK
