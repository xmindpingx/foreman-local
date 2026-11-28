# How the model's fix record works

docs/decisions/model-brain.md is the only fix record. When the task's decision_log option is on, scripts/run.sh appends it to the prompt for every gate try.

## Standing rule: every harness option is a wizard option
Each harness behaviour we add or change (retry limits, off-track timing, fallback, decision log, skills, models) is set in the wizard and stored in data/task.json. run.sh reads it from there. An environment variable may override it for one-off runs, but the wizard is the default.

## Where things go
- docs/decisions/model-brain.md: fixes, confirmed causes and what to avoid. Read by the model. Keep it under about 100 lines.
- data/mistakes.jsonl: raw evidence rows, gitignored. Cite them as "row N" in the brain.
- runs/bug-tracker.jsonl: open gate issues, gitignored.
- config/known_fixes.json: retired. Nothing in the run path reads it.

## When to add an entry
- After a run, once a fix is verified by a test or a run log.
- When an owner decision changes how gates are judged or retried.
- Not for guesses. Unconfirmed causes go in the plan, not the brain.

## Entry format
    - Symptom or error (cite the row or log).
    - Fix, with the file and commit, or "Confirmed cause" if not fixed.
    - Avoid: what the agent or a human should not do again.
