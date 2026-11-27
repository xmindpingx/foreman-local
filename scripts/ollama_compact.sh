#!/usr/bin/env bash
# Dedicated Ollama for the resident compaction model (FM_compact). Separate from the main
# Ollama on 11434, so OLLAMA_MAX_LOADED_MODELS=1 there cannot evict it. CPU only (no GPU devices),
# so it never competes with the main server for VRAM. Run under PM2 as fm-ollama-compact.
set -euo pipefail
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_MODELS=/home/dad/ai-stacks/shareddata/ollama/models
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_KEEP_ALIVE=-1
export HIP_VISIBLE_DEVICES=-1
export CUDA_VISIBLE_DEVICES=-1
exec /usr/local/bin/ollama serve
