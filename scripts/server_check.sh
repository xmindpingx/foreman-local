#!/usr/bin/env bash
# One command for the local agent to verify the whole server: install, unit tests, e2e. Prints one line per step and exits non-zero on the first failure.
# Usage (from the run folder): bash server_check.sh
set -u
cd "$(dirname "$0")/.." 2>/dev/null || true
step() { local name="$1"; shift; if out="$("$@" 2>&1)"; then echo "OK $name"; else echo "FAIL $name"; echo "$out" | grep -iE 'error|fail|✖|not ok' | head -8; exit 1; fi; }
step "npm-ci-server" bash -c 'cd server && npm ci --no-audit --no-fund'
step "unit-tests" bash -c 'cd server && node --test "test/*.test.js"'
step "e2e" bash server/test/e2e.sh
echo "ALL OK"
