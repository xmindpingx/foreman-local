# GPU gate lock + ForeManLocal overrides — design

Date: 2026-11-26 · Status: draft for owner approval
Repos touched: `GOD_MODE` (idle gate), `aistats` (UI), `ForeManLocal` (launcher, config)

## 1. Intent

While ForeManLocal runs overnight on the RX 6800, nothing else the host controls
should be scheduled onto the GPU/VRAM. The owner also needs a manual
"closed for maintenance" switch in aistats that reserves the GPU for
ForeManLocal even when no run is active. Separately, ForeManLocal needs its
own settings that strictly beat any global OpenCode settings, editable from a
new ForemanLocal page in aistats and grown over time as needs are found.

## 2. Goals

- G1. The idle gate has a **GPU lock**. While locked, every local GPU decision
  for any caller becomes `hold` (interactive) or `enqueue` (background), with
  the reason `GPU reserved for ForeManLocal (<holder>)`. Cloud decisions are
  unchanged. Queued jobs are not drained while locked.
- G2. Two independent holders, either one locks the gate:
  - **run hold**: set by the ForeManLocal launcher when a run starts, cleared
    when it exits.
  - **manual hold**: the aistats maintenance switch.
- G3. A crashed/killed ForeManLocal run never leaves the gate locked: a run
  hold whose process is gone is treated as released.
- G4. New aistats page `/foremanlocal`: shows lock state (locked/open, which
  holders, since when, run PID) publicly read-only; owner can flip the
  maintenance switch and edit ForeManLocal overrides.
- G5. ForeManLocal overrides live in ForeManLocal's repo and are applied to its
  OpenCode sessions with higher priority than global settings, using
  OpenCode policies where settings alone can't win. First overrides:
  local-only models (already in `opencode.json`), provider lock to `ollama`,
  and blocking the global `model-rescue.ts` failover plugin.

## 3. Non-goals

- Not blocking processes that never ask the gate (manual `ollama run`, other
  OpenCode projects, hand-started ComfyUI). Owner choice: gate-level only.
  A later Ollama-front proxy may be added; nothing here should prevent it.
- Not changing ForeMan's routing, quota pool math, or the hosted_only default.
- Not building the full override catalogue now — only the mechanism and the
  first entries.

## 4. Anti-goals

- A stale lock silently blocking GOD_MODE local work for days.
- Any public (unauthenticated) way to flip the lock or edit overrides —
  aistats is internet-exposed at ai.switz.me.
- ForeManLocal quietly falling back to a cloud model.

## 5. Constraints (verified)

- Gate decisions are in `GOD_MODE/scripts/idle_gate.py` `decide()`; callers:
  `check` (ForeMan pre-dispatch) and `worker` via `claim_next()`.
  `hosted_only` already exists and defaults to `True`; the lock is a separate,
  additional rule (it must still apply if the owner later sets
  `hosted_only: false`).
- `GOD_MODE/var/` is gitignored; gate state already lives there.
- aistats: stdlib HTTP server (`server.py`), owner POSTs need token session +
  CSRF + same-origin (`lib/auth.py`); PM2 app `aistats-site`, port 8101.
  Its AGENTS.md requires: checks, commit, push, restart, confirm HTTP 200.
- All three run as user `dad` on the same host, so PID liveness via `/proc`
  is valid.
- OpenCode config: global < project; non-conflicting keys merge.
  OpenCode policies: last match wins; a denied plugin is not loaded; **a
  project policy cannot override a global policy** — so if the global config
  has its own policy allowing a cloud provider or plugin, the project can't
  undo it. Settings-level overrides do win over global settings.
- `ForeManLocal/scripts/overnight.sh` currently only prints instructions; it
  does not launch OpenCode.

## 6. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Shared lock file `GOD_MODE/var/gpu_lock.json` read by the gate, written by aistats + launcher | Settings stay separate from live state; dead-run detection easy; three writers need atomic writes | **Chosen by owner** |
| B | Flag in `idle_gate.json` | Simplest, but three writers on the settings file; crash leaves config locked | Rejected |
| C | Endpoint on `gate_gui.py` (:8998) | Single writer, but locking fails whenever the GUI is down | Rejected |

## 7. Design

### 7.1 Lock file — `GOD_MODE/var/gpu_lock.json`

```json
{
  "version": 1,
  "manual": {"locked": true, "since": 1795750000, "by": "aistats", "reason": "maintenance"},
  "run":    {"pid": 12345, "pid_start": 987654, "since": 1795750000,
             "holder": "ForeManLocal", "task": "todo-smoke"}
}
```

- Either key may be absent/null. Writes are atomic (temp file + rename),
  mode 0600, with a short `fcntl.flock` on a sibling `.lock` file so
  read-modify-write from different writers can't clobber each other.
- **Liveness:** a run hold is live only if `/proc/<pid>` exists and its
  start time (field 22 of `/proc/<pid>/stat`) equals `pid_start` (guards PID
  reuse). Dead holds are ignored by readers and removed on the next write.
- Shared helper: a small stdlib module `GOD_MODE/tools/gpu_lock.py` with
  `read_state()`, `is_locked() -> (bool, [reasons])`, `set_manual(locked, by, reason)`,
  `acquire_run(pid, holder, task)`, `release_run(pid)`. CLI:
  `python3 tools/gpu_lock.py status|lock|unlock|acquire --pid N --task T|release --pid N`.
  aistats imports it by path (same pattern as quota_view importing pipos);
  ForeManLocal's launcher calls the CLI.
- Missing or unreadable file = **open** (fail-open), and the gate adds a note.
  Rationale: the anti-goal is a lock that blocks work forever; ForeManLocal
  itself doesn't depend on the gate to run.

### 7.2 Gate behaviour (`idle_gate.py`)

- In `decide()`, before the existing branches: if `is_locked()` and the task
  would use local GPU (any route `local`/`queue`, and `generation`), the
  outcome is: background → `enqueue`; interactive/tiny → `hold` if no cloud
  route, else `cloud` as today. Reasons get `GPU reserved for ForeManLocal
  (manual|run pid N)`. Output JSON gains `"gpu_lock": {...state...}`.
- `claim_next()` (worker) claims nothing while locked.
- `metrics`/`queue` output show lock state. `gate_gui.py` Overview shows a
  "GPU reserved" alert while locked.
- Tests in `GOD_MODE/tests/test_idle_gate.py`: locked/open × background/
  interactive/generation, dead-PID hold ignored, PID-reuse guard, missing
  file = open.

### 7.3 ForeManLocal launcher — `ForeManLocal/scripts/run.sh`

- Two modes:
  - `run.sh` — interactive TUI: `opencode --agent foreman-local` in the
    ForeManLocal directory.
  - `run.sh --auto [task-slug]` — unattended overnight:
    `opencode run --agent foreman-local "<prompt>"`, where the prompt tells the
    agent to execute the task in `data/task.json` (the agent file
    `.opencode/agents/foreman-local.md` already defines that workflow). If a
    slug is given it must match `data/task.json`'s `task`, else run.sh exits
    with an error (no guessing).
- **Lock holder = the opencode process, not bash.** run.sh starts opencode as
  a child, calls `gpu_lock.py acquire --pid <opencode pid>`, `wait`s, then
  releases; `trap` on EXIT/INT/TERM forwards the signal and releases. If bash
  is SIGKILLed, opencode is still alive so the hold stays correctly live, and
  it lapses on its own when opencode exits (G3 via PID liveness).
- `overnight.sh` becomes a thin wrapper for `run.sh --auto`.
- Before launching, run.sh runs `apply_overrides.py` (7.4).
- If `GOD_MODE/tools/gpu_lock.py` is missing, run.sh warns and continues
  (ForeManLocal must not be blocked by GOD_MODE being absent).

### 7.4 ForeManLocal overrides

- Defaults: `ForeManLocal/config/overrides.default.json` (committed).
  Live values: `ForeManLocal/config/overrides.json` (gitignored; created from
  defaults on first run). Web saves never dirty the git tree, so the overnight
  agent can't commit or revert them.

```json
{"version": 1,
 "overrides": {
   "lock_providers_to_ollama": true,
   "block_plugin_model_rescue": true,
   "pin_hidden_agents_local": true
 }}
```

- A generator `ForeManLocal/scripts/apply_overrides.py` writes the managed
  keys (`policies`, `enabled_providers`, hidden-agent models) to
  `ForeManLocal/.opencode/opencode.json` (gitignored, generated). OpenCode
  ranks `.opencode/` config above the direct `opencode.json`, so managed
  keys win while the committed `opencode.json` stays hand-edited and stable.
  The generator validates JSON and never touches `opencode.json`. `run.sh` runs it before
  launching OpenCode, so the config always reflects the toggles.
- Each override is a registry entry in the generator: id, label, description,
  type (checkbox for now), and the config patch it produces. Adding a future
  override = one registry entry; the aistats page renders from that registry
  (`apply_overrides.py --describe` prints it as JSON), so the UI never needs
  a code change for a new checkbox.
- First three overrides map to:
  - `lock_providers_to_ollama` → `enabled_providers: ["ollama"]` plus policies
    `provider.use * deny`, `provider.use ollama allow`.
  - `block_plugin_model_rescue` → policy `plugin.use
    /home/dad/.config/opencode/plugins/model-rescue.ts deny`.
  - `pin_hidden_agents_local` → compaction/title/summary/general/explore models
    (current values).
- **Required vs optional.** The core local-only overrides
  (`lock_providers_to_ollama`, `pin_hidden_agents_local`) are `required: true`
  in the registry: the page shows them as locked on and the save handler
  refuses to turn them off (anti-goal: no cloud fallback). Future overrides
  default to optional checkboxes; switching one off removes its managed keys.
- Global *policies* outrank project policies — see §11 (owner decision).

### 7.5 aistats page — `/foremanlocal`

- `lib/foremanlocal_view.py`: builds view from `gpu_lock.read_state()` and
  `apply_overrides.py --describe` + current `overrides.json`.
- GET `/foremanlocal` (public read-only: lock state, holders, since, run
  task; override names + on/off). GET `/api/foremanlocal` JSON.
- Owner POSTs (same auth/CSRF/same-origin as `/settings/*`):
  `/foremanlocal/lock` (`locked=1|0`, optional reason),
  `/foremanlocal/overrides` (checkbox form). Saving overrides writes
  `overrides.json` atomically and runs `apply_overrides.py`; it does not
  restart a running OpenCode session (page says changes apply on the next run).
- Nav link from `/stats` and `/settings`. Flash messages like existing ones.
- Tests: `tests/test_foremanlocal_page.py` (render locked/open, owner-only
  POST refused without session/CSRF).

## 8. Decided by owner

- Both triggers: automatic run hold + manual aistats switch.
- Shared lock file (approach A).
- ForeManLocal overrides strictly beat global settings, managed from a new
  aistats ForemanLocal page, added incrementally.

## 9. My calls (owner can override)

- Lock strength: gate-level only (owner didn't answer; assumed).
- Fail-open on missing/corrupt lock file; dead run holds auto-ignored.
- Public read-only view of lock state; all writes owner-only.
- Overrides stored in ForeManLocal repo; config generated, not hand-edited
  for managed keys.
- Override changes apply on the next run, not live.

## 10. Left to the builder

File-internal structure, exact HTML/CSS (match existing aistats style),
test fixture layout, flash message wording, CLI output format.

## 11. Global config check (owner chose "check global", done 2026-11-26)

Read `~/.config/opencode/opencode.json` (secrets not read):

- **No `policies`** at global level (top-level or experimental), so ForeManLocal's
  project policies are not outranked today. Project-level overrides are
  sufficient; no isolation or global edit needed.
- Global uses the newer `agents`/`providers` keys and pins `compaction`,
  `title`, `summary`, `explore`, `plan` to `openai/gpt-6-luna`; its `ollama`
  provider whitelists only three qwen models. This was the root cause of the
  cloud compaction. Fixed separately in ForeManLocal commit `ef9a31d`
  (project now uses the same keys, its own FM whitelist, and the policies
  below). The override generator in 7.4 must therefore write the **new** key
  names (`agents`, `providers`, `policies`).
- `~/.config/opencode/plugins/model-rescue.ts` is auto-loaded globally and can
  switch a failing session to a cloud model → blocked by the
  `block_plugin_model_rescue` override (policy already in place).
- `~/.config/opencode/plugins/gpu-lease.ts` is an inert stub ("intentionally
  not installed"); this design does not use or depend on it.
- Guard in the gate lock page: show a warning if a global `policies` block
  ever appears, since it would outrank ForeManLocal's.
