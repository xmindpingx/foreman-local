# ForeRunLocal

Overnight autonomous coding system powered by **local models on the RX 6800 (gfx1030, 14 GB VRAM budget)**.

The ForemanLocal agent uses three 14 GB-safe local profiles, a jury/verification pipeline, zero-pause autonomy, and a cloud-fallback-when-stuck design. Runs overnight while the owner sleeps.

## Models (all built via custom Modelfiles, zero CPU offload)

| Role | Model | Base | num_ctx | Notes |
|---|---|---|---|---|
| Architect / Orchestrator | `FM_ARCHITECT` | qwen2.5:14b-instruct | 24576 | `models/Modelfile.architect` |
| Coder | `FM_CODER` | qwen2.5-coder:14b | 24576 | `models/Modelfile.coder` |
| Vision / Image Auditor | `FM_VISION` | qwen2.5vl:7b | 16384 | `models/Modelfile.vision` |

Build: `ollama create FM_<role> -f models/Modelfile.<role>`

## Overnight run

```bash
opencode --auto
```

## Jury / Verification

```bash
python3 scripts/jury.py   # reads data/task.json checks
```

Fix loop: max 3 attempts per failed check, then cloud escalation.

## Setup

```bash
bash scripts/setup.sh
bash tests/smoke.sh
```

## Hardware constraints honored

- 14 GB VRAM ceiling (owner policy, 2026-11-15) — models stay fully on gfx1030, no CPU offload.
- ROCm: `HSA_OVERRIDE_GFX_VERSION=10.3.0`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_MAX_LOADED_MODELS=1`.
- KV cache: q8_0, context 24576 (32768 for coder/architect where headroom allows, 16384 vision).
- Anti-fabrication, no-truncation, mandatory clickable `### Next Actions`.
- Cloud fallback only when totally stuck after 3 failed local fix attempts.

## Safety

- `rm -rf *` denied, `git push --force*` denied.
