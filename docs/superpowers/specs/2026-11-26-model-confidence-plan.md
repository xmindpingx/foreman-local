# Model confidence: tuning, training and verification — draft plan

Date: 2026-11-26 · Status: DRAFT for owner decisions (only the evidence layer is built)

## 1. Starting point (measured, not estimated)

- The evidence store (data/model_evidence.jsonl) is empty. All four FM models show confidence none.
- scripts/benchmark.sh now records its result, but no benchmark has been run through it.
- data/jury_verdicts.jsonl holds one FAIL ("no checks defined"). The jury does not record which model did the work, so no verdict can be credited to a model yet.
- No training or fine-tuning has been run for any FM model. Modelfile parameters are the only tuning so far.

## 2. Confidence levels (scripts/evidence.py)

| Level | Rule (current) |
|---|---|
| none | no benchmark and no verdict |
| low | benchmark recorded, no PASS verdict in the window |
| medium | at least one PASS verdict in the window |
| high | at least 3 PASS verdicts across at least 2 tasks in the window |

The 30-day window, 3 verdicts and 2 tasks are my starting values, not measured. Tuning and training notes are shown but do not raise the level.

## 3. Verification loop (what raises confidence)

1. Each run records which model did the work. This needs a jury change: write the model into each verdict.
2. The jury runs the task's checks (build, lint, test). PASS or FAIL is recorded per model and task.
3. A fixed task set per model role (coder, architect, compaction) gives comparable results across tuning changes.
4. Confidence changes only through recorded verdicts. A model edit should start a new count for that model.

## 4. Tuning (cheap, reversible, first)

- Knobs in the Modelfiles: temperature, top_p, repeat_penalty, num_ctx, system prompt.
- Each change becomes a new Modelfile variant (for example FM_coder-t2), benchmarked and verdict-tested against the same task set. The current model stays until the variant has more PASS verdicts.
- Record every change with evidence.py record-note MODEL tuning "...".

## 5. Training (expensive, later)

- Options: (a) tuning only, no training; (b) LoRA fine-tune on accepted diffs from past PASS runs; (c) distillation from a cloud model. Option (c) conflicts with local-only and is excluded unless you approve it.
- Any training needs a dataset built only from verified PASS runs, a held-out task set, and a PASS/FAIL comparison against the base model before new weights replace the old ones.
- Nothing on the aistats page starts training. It records a request for you or the agent to act on.

## 6. Safety rules

- No cloud models in verification, tuning or training (local-only rule).
- Confidence comes only from recorded evidence. No level is set by hand.
- A required override cannot be turned off from the page.

## 7. Conflicts to resolve first

- data/task.json has "cloud_escalation": true. That contradicts the local-only rule. Set it to false, or confirm escalation goes only through the zero-billing pool.
- The jury must record the model per verdict (see section 3, step 1).

## 8. Owner decisions needed

1. Are the thresholds in section 2 acceptable, or should high require more tasks?
2. Training: tuning only for now, or plan a LoRA path later?
3. Should cloud_escalation be set to false in task.json?
4. Which task set defines each model role (coder, architect, compaction)?

## 9. Owner decisions (2026-11-26)

1. Thresholds accepted (section 2 values).
2. Tuning first; no fine-tuning now.
3. cloud_escalation set to false in data/task.json for tuning. Overnight, cloud is allowed only when the local model is broken or unavailable, and only through a zero-billing pool entry. Today the pool has no verified zero-billing entry, so overnight there is no cloud fallback; a failed local run stops and is recorded.
4. Task set per role: a fixed list of tasks with pass/fail checks for each model role (coder, architect, compaction). Every model is scored on the same tasks, so results can be compared across tuning changes.

## 10. "Training" as behavior checks (owner's definition)

Training here means teaching the local models to avoid specific failures, and checking that they do. Each failure type gets an automatic detector run on the transcript, and a verdict counts only if the detector finds no failure:

- Fabrication: claims a test or build passed without a matching run, or cites a file or function that does not exist in the repo.
- Repetition: the same tool call or the same paragraph repeated beyond a set count.
- Stuck: no new file change or test result across N consecutive turns.
- Mistake learning: each FAIL writes a short lesson (what failed, which check) to data/lessons.md, and the next run of that task loads the lessons first. Whether this improves results is measured by the verdicts, not assumed.

Detector thresholds (N, repeat count) are starting values to be set during tuning.
