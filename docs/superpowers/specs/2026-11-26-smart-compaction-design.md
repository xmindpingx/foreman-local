# Smart compaction + ForeManLocal cloud pool — design

Date: 2026-11-26 · Status: draft for owner approval · Project 1 of 2
(Project 2 = GPU gate lock, see `2026-11-26-gpu-gate-lock-design.md`.)
Repos touched: `ForeManLocal` (router, pool, config), `aistats` (ForemanLocal admin page)

## 1. Intent

Overnight ForeManLocal sessions compact their history often. Compacting on a
14B model that has to be swapped in (Ollama runs one model at a time) or
on a busy GPU stalls the agent loop. Owner wants compaction to go to the
cheapest place that works right now: a small model kept loaded in RAM,
the FM model already loaded, a free cloud model from ForeManLocal's **own**
simple usage pool, or (last) deterministic pruning. Built and proven in
ForeManLocal first; may go global later.

Owner rule for all features: **every option is manageable from the
ForemanLocal admin page in aistats.** This project creates that page.

## 2. Goals

- G1. Compaction never stalls on a model swap or a saturated GPU when a
  cheaper tier is available.
- G2. Compaction never fails outright: the last tier is LLM-free pruning.
- G3. Cloud use is simple and visible: an ordered list of $0 models, per-model
  daily caps, a local usage log, cooldown on rate limits. Nothing else.
- G4. Privacy guardrails: per-task `local_only`, and a secret-pattern scan that
  forces local/pruning when the history looks like it contains credentials.
- G5. aistats `/foremanlocal` page: router health, recent compaction decisions,
  pool usage today, and owner-only editing of all router and pool settings.

## 3. Non-goals

- Not touching the global usage pool, idle gate, or `quota.py` (read nothing
  from them, write nothing to them). The ForeManLocal pool is standalone.
- Not changing compaction for other projects (global stays as is for now).
- No paid models. No cost math beyond "is it $0 and under my cap".
- No dashboards beyond the one page.

## 4. Anti-goals

- Compaction silently sending private code to cloud when the task said local.
- A pool that grows the complexity of the global pool (multiple windows,
  verdict files, spend guards). If a feature needs more than one JSON file,
  one log, and one function to pick a model, it's out of scope.
- Any key value appearing in logs, the page, or git.

## 5. Constraints (verified 2026-11-26)

- Host: RX 6800 15.98 GB VRAM, 46 GB RAM (~22 GB used at check). FM 14B
  profiles load ~11.5–12.5 GB VRAM. Gate VRAM ceiling 15.0 GB; owner rule:
  no single loaded model >14 GB.
- Installed small models: `qwen2.5:3b`, `qwen2.5:1.5b`, `gemma4:e2b`.
  `qwen2.5:3b` was observed loaded with 0 GB VRAM (CPU/RAM-resident works).
- Ollama runs with `OLLAMA_MAX_LOADED_MODELS=1` (systemd override), which
  counts CPU-resident models too.
- OpenCode compaction model is static config (`agents.compaction.model`);
  plugin docs don't confirm a hook that can swap it, so the router is a
  model endpoint, not a plugin.
- ForeManLocal `opencode.json` policies currently allow only provider
  `ollama`; the router needs its own provider id allowed.
- Configured cloud providers with keys (aistats metadata): openrouter, groq,
  cloudflare (workers ai / ai gateway), openai, huggingface; plus local
  `gemini-relay` (127.0.0.1:8200, OpenAI-compatible). Global routing snapshot
  shows OpenRouter's usage API returning 401 — pool must not rely on
  provider usage APIs; it counts locally.
- Keys live in `~/.config/opencode/quota-shared/secrets.txt` (0600). Readable
  by user `dad` at runtime; never print or copy values.
- aistats conventions: stdlib server, owner POSTs need session + CSRF +
  same-origin; checks, commit, push, PM2 restart, confirm HTTP 200.

## 6. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Local OpenAI-compatible **compaction router** as a model endpoint | Works regardless of OpenCode hooks; reacts per compaction; one extra service | **Chosen** (only sensible way) |
| B | OpenCode plugin swapping the compaction model | Depends on a hook the docs don't confirm; can break silently | Rejected |
| C | `run.sh` picks local vs cloud at launch | Can't react when the GPU fills up mid-run | Rejected |

## 7. Design

### 7.1 Router service — `ForeManLocal/compactor/`

- Python stdlib HTTP server on `127.0.0.1:11500` (port configurable), PM2
  app `foremanlocal-compactor` (works for TUI sessions not started by run.sh).
- Endpoints: `POST /v1/chat/completions` (streaming SSE and non-streaming),
  `GET /v1/models` (lists `auto`), `GET /healthz`, `GET /status` (JSON: tier
  availability, resident model loaded?, pool state, last decision).
- OpenCode wiring (in `opencode.json`, via the overrides generator later):
  provider `fmcompact` (`@ai-sdk/openai-compatible`, baseURL
  `http://127.0.0.1:11500/v1`, model `auto`), `agents.compaction.model =
  fmcompact/auto`, policy `provider.use fmcompact allow`. Only compaction
  uses it; `title`/`summary` stay on FM_architect (my call; can move later).
- If the router is down, OpenCode compaction errors. Mitigation: run.sh checks
  `/healthz` before launch and starts the PM2 app if needed; page shows status.

### 7.2 Tier selection (per request)

Inputs: estimated input tokens (chars/4 over the messages), Ollama
`/api/ps` (what's loaded), GPU busy % (`/sys/class/drm/card*/device/gpu_busy_percent`),
task flags from `ForeManLocal/data/task.json`, router settings.

1. **Resident** — `FM_compact` (Modelfile from `qwen2.5:3b`, `num_gpu 0`,
   `num_ctx 32768`, `keep_alive -1`) if loaded and tokens ≤ its ctx.
2. **Loaded FM** — whichever `FM_*` model is loaded, if GPU busy % < threshold
   (default 80) and tokens ≤ its ctx (24576 / 16384). Never triggers a load.
3. **Cloud** — only if mode allows (see 7.4) and the secret scan is clean:
   `pool.pick(tokens)`; on HTTP 429/5xx → cooldown that model, try next.
4. **Prune** — deterministic summary: system prompt, last N turns verbatim
   (default 6), plus an extracted block of file paths, `data/decisions.md`
   lines, and lines containing error/fail/TODO from dropped turns; old tool
   outputs replaced by one-line stubs. Returned as a normal completion.

Every decision appends to `ForeManLocal/data/compaction_log.jsonl`:
`{ts, tier, model, reason, est_tokens, duration_ms, ok}` — no content.

### 7.3 Resident model and the Ollama limit

- Owner didn't answer residency; **my call: RAM/CPU** (`num_gpu 0`) so it
  never competes with the 14B model for VRAM.
- Holding it loaded alongside an FM model needs `OLLAMA_MAX_LOADED_MODELS=2`.
  **My call:** the plan includes this as a separate step that requires the
  owner's explicit yes at build time (host-wide change). Until then tier 1
  is simply unavailable and tier 2 covers most compactions (during a single
  overnight session the loaded FM model is idle while compaction runs).
- Before relying on tier 1, a benchmark script times `FM_compact` on real
  context sizes (8k/16k/24k) and reports seconds; results shown on the page.
  If too slow, owner can disable tier 1 there.
- "Eject when needed": router exposes owner action to unload the resident
  model (`keep_alive: 0`) and reload it; also shown on the page.

### 7.4 Privacy / mode

- Router setting `cloud_mode`: `auto` (default, owner's stated preference:
  cloud is the fallback after local) | `never`.
- Per task: `data/task.json` `"local_only": true` → tiers 1, 2, 4 only.
- Secret scan on the outgoing messages (regexes for common key/token formats,
  `-----BEGIN`, `password=`, `.env`-style `KEY=value` with long values): if
  hit, skip cloud and log reason `secret_pattern` (no match content logged).

### 7.5 ForeManLocal cloud pool — `ForeManLocal/compactor/pool.py`

- Config `ForeManLocal/config/cloud_pool.json` (live, gitignored; defaults in
  `cloud_pool.default.json`, committed):

```json
{"version": 1,
 "models": [
   {"id": "openrouter-free", "enabled": true,
    "base_url": "https://openrouter.ai/api/v1", "model": "<verified $0 id>",
    "key_name": "OPENROUTER_API_KEY",
    "daily_requests": 200, "daily_tokens": 2000000, "cooldown_minutes": 15}
 ]}
```

- Order in the list = priority. Builder seeds the default list from providers
  that already have keys (openrouter, groq, cloudflare workers ai,
  gemini-relay) using model ids verified as $0 from each live catalog at build
  time; no unverified ids ship.
- Usage log `ForeManLocal/data/cloud_usage.jsonl`:
  `{ts, id, req_tokens, resp_tokens, status}`. "Today" = local calendar day
  (America/Phoenix).
- `pick(tokens)`: first enabled model where today's requests < cap, today's
  tokens + estimate ≤ cap, and not in cooldown. Cooldown state is derived from
  the log (last 429 within `cooldown_minutes`), so there's no extra state file.
- Keys: read `key_name` from `secrets.txt` at call time (KEY=value lines);
  never logged, never returned by any endpoint.

### 7.6 aistats `/foremanlocal` page (created in this project)

- Public read-only: router health, tier availability, last 20 compaction
  decisions (tier/reason/tokens/time), pool table (model, enabled, used/cap
  today, cooldown), benchmark results. GET `/api/foremanlocal` JSON.
- Owner-only POSTs (existing auth/CSRF/same-origin):
  - `/foremanlocal/compaction` — `cloud_mode`, GPU busy threshold, tier
    enable/disable (1–4, tier 4 can't be disabled), prune N turns.
  - `/foremanlocal/pool` — per model: enabled, order (up/down), daily caps,
    cooldown. Adding a model: id, base_url, model, key_name (a key *name*
    only; the page never accepts or shows key values).
  - `/foremanlocal/resident` — unload / reload resident model.
- Writes go to ForeManLocal's gitignored live config files atomically; router
  re-reads config on each request (no restart needed).
- Built so project 2 adds a "GPU lock" section and the overrides list to the
  same page.

### 7.7 Files

- `compactor/server.py`, `compactor/tiers.py`, `compactor/pool.py`,
  `compactor/prune.py`, `compactor/secrets_scan.py`
- `models/Modelfile.compact`
- `config/compaction.default.json`, `config/cloud_pool.default.json`
  (+ gitignored live copies)
- `scripts/benchmark_compact.sh`
- `tests/test_compactor_*.py` (stdlib unittest; fake Ollama/cloud servers)
- aistats: `lib/foremanlocal_view.py`, server routes, page section, tests.

## 8. Decided by owner

- Smart compaction tiers: local small model → cloud ($0, "most free I have
  in any provider") → pruning fallback; built in ForeManLocal first.
- ForeManLocal gets its own simple cloud usage pool, not the global one.
- Every feature's options are managed on the aistats ForemanLocal page.
- Order: this project first, then the GPU gate lock.

## 9. My calls (owner can override)

- Router as a model endpoint (only workable way); PM2-supervised.
- Resident model in RAM/CPU; `MAX_LOADED_MODELS=2` as a gated step.
- Tier 2 (loaded FM model) added between resident and cloud — avoids cloud
  for most compactions with zero swap.
- Cloud allowed by default as fallback (`cloud_mode: auto`), with
  `local_only` per task and secret scan forcing local.
- Only compaction routes through the router; title/summary stay on FM_architect.
- Pool counts usage itself; no provider usage APIs.
- Page is publicly readable (no content, no keys); all writes owner-only.

## 10. Left to the builder

Internal module layout, SSE framing details, regex list for the secret scan
(must cover common formats), prune extraction heuristics, exact HTML/CSS
(match aistats style), test fixtures, default caps per provider.

## 11. Owner decisions (2026-11-26, answers to builder-check questions)

1. **Wiring:** the router is **not** wired into `opencode.json` by this project's
   first build. It is built and tested standalone, and wired in with the
   overrides generator (project 2).
2. **Unknown task / session (no `data/task.json`, stale, or shared):** **wait**,
   don't allow cloud. The router holds the request (bounded wait, then
   prune-only, never cloud) until the task is identified.
3. **Billing:** **no paid or billable cloud use at all.** Only providers and
   accounts confirmed to be on a free plan with no card on file. Caps sit
   under each provider's free limit. Any provider that cannot be confirmed
   free is excluded from the pool.

## 12. Cloud escalation rule for the whole run (owner decision)

- Try **local first**, for every task.
- A **jury rejection** counts as a failed local attempt. After **3 failed local
  attempts on the same task**, make **one cloud attempt** for that step.
- After the cloud attempt completes (success or failure), **resume local** for
  the task. Cloud is never the default for the next step.
- Cloud attempts use only the zero-billing pool from §11, item 3.
- Every cloud use is logged in `cloud_usage.jsonl` with the task id and reason
  `local_failed_3x`.
