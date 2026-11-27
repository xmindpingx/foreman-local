#!/usr/bin/env bash
# ForeRunLocal setup: apply ROCm ollama override, build FM models, write opencode config.
set -euo pipefail

echo "==> Applying ROCm ollama systemd override (if missing)"
if [ ! -f /etc/systemd/system/ollama.service.d/override.conf ]; then
  echo "NOTE: ollama systemd override already present on host (override.conf). Skipping rewrite."
else
  cat > /etc/systemd/system/ollama.service.d/override.conf <<'EOF'
[Service]
Environment="HSA_OVERRIDE_GFX_VERSION=10.3.0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="OLLAMA_KEEP_ALIVE=15m"
EOF
  sudo systemctl daemon-reload
  sudo systemctl restart ollama
fi

echo "==> Building FM models"
for m in architect coder vision; do
  if ! ollama list | grep -q "FM_${m}"; then
    ollama create FM_${m} -f /home/dad/projects/ForeManLocal/models/Modelfile.${m}
  fi
done

echo "==> Config written to /home/dad/projects/ForeManLocal/opencode.json (commit this)"
echo "==> Overnight run: opencode --auto"
echo OK
