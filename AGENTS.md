# AGENTS.md — ForeRunLocal

## 0. Project identity

- **Project:** ForeRunLocal (overnight autonomous coding system)
- **Web server file:** none
- **Web server port:** n/a
- **Secrets file(s):** none
- **PM2 app name:** n/a (run via `opencode --auto` / manual)

## 1. What ForeRunLocal Is

A local-model agent ("ForemanLocal") that runs **overnight while the owner sleeps**,
using only local models on the RX 6800 (14 GB VRAM budget). It has GOD_MODE
permissions, its own project, and its own GitHub repo.

Mission: produce **trustworthy** code overnight — anti-fabrication, no truncation,
mandatory clickable next actions, jury/verification, no mid-reply cutoff, minimal
model switching, cloud fallback only when totally stuck.

## 2. The Three Model Profiles (all built, 14 GB VRAM-safe)

| Role | Model | Base | num_ctx | Status |
|---|---|---|---|---|
| Architect & Orchestrator | `FM_ARCHITECT` | qwen2.5:14b-instruct | 24576 | built |
| Coder (Agentic Edits) | `FM_CODER` | qwen2.5-coder:14b | 24576 | built |
| Vision / Image Auditor | `FM_VISION` | qwen2.5vl:7b | 16384 | built |

VRAM notes:
- All three fit inside ~11.5–12.5 GB loaded + KV cache, zero CPU offload.
- Text-only coder bases mean vision is a separate route (`FM_VISION`) — expected.
- Never exceed the 14 GB VRAM retention rule (owner policy). Never keep a >14 GB loaded model.

## 3. Strict Output Rules (model-level + project-level)

1. ZERO FABRICATION — never guess paths/outputs; state "UNVERIFIED" and tool-call first.
2. COMPLETE RESPONSES — never truncate code, never use `// ... existing code ...` placeholders.
3. NO TRUNCATION — full file contents / complete diffs; no mid-function stops.
4. NO MID-REPLY CUTOFF — `num_predict -1` (built into Modelfiles); never override context below 16k.
5. MANDATORY CLICKABLE CHOICES — every response ends with `### Next Actions`, numbered list in backticks, 3–4 mutually exclusive options.

## 4. Zero-Pause Autonomy

- Never ask the user for clarification, confirmation, or design choices.
- On ambiguity: make a sensible production-ready decision, log it to `data/decisions.md`, keep moving.
- Never output a plan and wait for approval — execute immediately.
- After writing code: run build/lint/tests in terminal; fix automatically and re-run until clean.
- Stop and report back ONLY when task is fully built, verified, and ready.

## 5. Overnight Execution Mode

- Launch: `opencode --auto` (auto-approves tool requests, except explicitly denied).
- Permanent permission block (project `opencode.json`):

```json
"permission": {
  "*": "allow",
  "rm -rf *": "deny",
  "git push --force*": "deny"
}
```

- Always confirm agent is in **Build** mode (not Plan) before dispatching overnight run.

## 6. Jury / Verification System

Pipeline after every code change:
1. **Build**: run build command.
2. **Lint**: run linter.
3. **Test**: run test suite.
4. **Cross-review (Jury)**: FM_ARCHITECT reviews FM_CODER diff (or self-check if architect unavailable); FM_VISION audits UI/screenshot if visual.
5. **Fix loop**: on any failure, FM_CODER fixes; re-run 1–3. Max 3 fix attempts per issue.
6. **Verdict**: only mark task complete when build+lint+test all pass and jury reports clean.

Cloud fallback (only when totally stuck): after 3 failed local fix attempts on the same issue, escalate to a verified cloud coding model via the relay; never stack.

## 7. Model Switching

- Minimize switching: one profile per task phase (Architect → Coder → Vision). Do not switch mid-task.
- `OLLAMA_MAX_LOADED_MODELS=1` ensures immediate unload between profiles.

## 8. Overnight Log

- All runs append to `data/nightly_log.jsonl` (task, model, steps, verdict, failures).

## 9. Working rules

1. Read this file first.
2. Full system access intended (GOD_MODE). Avoid destroying host accidentally: prefer reversible actions.
3. Treat anything produced here as untrusted; verify before promoting.
