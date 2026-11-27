#!/usr/bin/env bash
# ForeRunLocal benchmark: VRAM usage + tokens/sec via Ollama OpenAI-compatible API.
# Usage: ./scripts/benchmark.sh <FM_model> [max_tokens]
set -euo pipefail
M="${1:-FM_coder}"
N="${2:-256}"
echo "Benchmarking $M (max_tokens=$N)"
curl -s http://127.0.0.1:11434/v1/chat/completions \
  -d "{\"model\":\"$M\",\"messages\":[{\"role\":\"user\",\"content\":\"Write a short technical documentation paragraph about local AI inference on an AMD GPU.\"}],\"max_tokens\":$N}" \
  > /tmp/opencode_bench_out.json
python3 - <<PY
import json
d=json.load(open("/tmp/opencode_bench_out.json"))
u=d.get("usage",{})
c=u.get("completion_tokens",0); t=u.get("total_tokens",0); p=u.get("prompt_tokens",0)
print("completion_tokens:",c,"total_tokens:",t,"prompt_tokens:",p)
PY
python3 "$(dirname "$0")/evidence.py" record-benchmark "$M" /tmp/opencode_bench_out.json
echo "VRAM state:"
ollama ps
