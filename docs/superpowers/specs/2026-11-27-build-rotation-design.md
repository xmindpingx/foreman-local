# Build rotation: ordered fallback (design, draft)

Status: draft, awaiting approval. No code is written until this is approved.

## Intent
Keep iOS and Android builds going when a free build quota runs out, by moving to the next service in a fixed order.

## Goals
- Use the free quotas in a fixed order: Expo EAS, then Codemagic, then GitHub Actions.
- Need no usage APIs: a switch happens only when the current service reports that its quota is used up.
- Run Fastlane on whichever macOS runner is active, for signing and TestFlight upload.

## Non-goals
- Paid plans, quota prediction, or balancing usage across services.
- Building iOS on this Linux machine.

## Approach (chosen: ordered fallback)
Per platform order, because Codemagic's free minutes cover macOS only:
- iOS: Expo EAS, then Codemagic (macOS M2), then GitHub Actions (macOS runner, which uses minutes at 10x).
- Android: Expo EAS, then GitHub Actions (Linux runner). Codemagic has no free Linux minutes, so it is skipped for Android.
- Fastlane runs inside the macOS runner for iOS signing and upload. It has no quota of its own.

## Rules
- Try the first service for the platform. If it reports quota exhausted, move to the next. Any other failure stops the run and is reported, not retried on another service.
- Log every service switch and its reason to runs/build-rotation.jsonl (a new file).
- Quotas are as listed on each service's public pricing pages; they are not checked against the owner's accounts.

## Open items for the implementation plan (not yet verified)
- The exact out-of-quota signal from each service (error text or exit code).
- Signing credentials for each service: where they are stored and how each service receives them.
- Whether EAS's low-priority queue delay matters for the rotation order.
