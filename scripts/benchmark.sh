#!/usr/bin/env bash
# Benchmark: actual VRAM usage + tokens/sec on RX 6800 via ollama ps.
# Usage: ./scripts/benchmark.sh <model>
set -euo pipefail
M="${1:-fm-coder}"
echo "Benchmarking $M"
/usr/bin/time -v ollama run "$M" "Write a python function that returns the fibonacci of n." 2>&1 | grep -Ei "Maximum resident|wall clock|Elapsed|tok|it/s" | head -20 || true
ollama ps
