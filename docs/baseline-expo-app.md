# Baseline test: Expo skeleton app (end-to-end)

This is the real-life test that ForeManLocal runs every time it is tuned. A run passes only when every gate in this document passes. Tuning is complete when **3 runs in a row** pass with no errors.

## Goal

A working Expo (React Native, TypeScript) skeleton with one codebase for iOS, Android and web. Every feature below must work end to end, with no errors and no warnings from the gates.

## Features (acceptance)

1. **Login and register.** Email plus password. Registration creates an unverified account.
2. **Admin settings.** An admin account can open a settings screen. Only admins can change settings.
3. **OAuth settings in admin.** The admin enters provider settings (client id, client secret, enabled flag) for quick login and quick sign-up. Disabled providers are hidden from the login screen.
4. **Email/password login with guest option.** Normal login, plus a "continue as guest" button. Guest is local only: no server account is created.
5. **User profile.** Change password (requires the current password). Account verification by email link.
6. **Password recovery.** Request a reset email. A reset works only when the account's email is verified. Reset tokens are single-use and expire.

## Stack (decided at build time, not from memory)

- App: Expo (latest stable SDK, version confirmed from the npm registry when the run starts), TypeScript, expo-router, Jest with jest-expo.
- Backend: Node.js with Express, SQLite (`better-sqlite3`), nodemailer. Lives in `server/` in the same repo. Runs locally.
- Mail in dev and tests: an SMTP capture sink on localhost. Tests read the verification and reset links from the sink. No real email is sent.
- OAuth in tests: a local stub provider. The real providers cannot be reached from an offline test run.

## Gates (all must pass, in this order)

| Gate | Command | Pass condition |
|---|---|---|
| G1 install | `npm ci` in app and server | exit 0 |
| G2 typecheck | `npx tsc --noEmit` | 0 errors |
| G3 web bundle | `npx expo export --platform web` | exit 0 |
| G4 iOS bundle | `npx expo export --platform ios` | exit 0 (JS bundle compiles; no Xcode needed) |
| G5 Android bundle | `npx expo export --platform android` | exit 0 (JS bundle compiles; no Android SDK needed) |
| G6 app unit tests | `npx jest` | all pass |
| G7 server tests | `ls server/test/*.test.js && node --test "server/test/*.test.js"` (fails when no test file exists) (Node 21 and later no longer expands a directory argument) | all pass; covers features 1 to 6 |
| G8 end-to-end smoke | start server, run `server/test/e2e.sh` | register, verify, login, guest, change password, reset, all succeed; every step printed |

Each gate writes its command and last 40 lines of output to the run folder. A gate that does not run counts as a fail.

## Limits (stated, not hidden)

- **iOS and Android native runtimes are not verified.** Gates G4 and G5 check that the JS bundles compile for those platforms. They do not run the app on a simulator or device. This machine has no Xcode and no Android SDK.
- **Real OAuth providers are not verified.** The stub provider checks the flow and the admin settings. Real credentials are needed for a live check, and they are not stored in the repo.
- A passing run means the gates pass. It does not mean a human has tried the app.

## Run rules (unattended)

- Each run starts in a fresh folder `runs/<task>-<timestamp>/` (gitignored). Nothing is written into the repo root.
- The agent never stops to ask a question during an unattended run. On a blocking error it retries up to `max_fix_attempts` (3), then logs the error to the mistake ledger and exits non-zero.
- Secrets are never printed. Test credentials are generated per run.
- After the agent exits, the jury runs the gates, writes the verdict, and records evidence. Attribution is to the model that ran the work.

## Tuning counter

- A run is a pass only if G1 to G8 all pass.
- Count consecutive passes. Any fail resets the count to 0.
- Done when the count reaches 3.

## Assumptions made while planning

- Verdicts are credited to the model that actually ran the work (foreman-local, FM_architect). If the work is later delegated to the coder, the coder is credited for the delegated parts.
- Each run gets its own folder under `runs/`. The two loose files in the repo root (`todo_store.py`, `test_todo_store.py`) are left alone and not deleted.
- The jury is wired into `scripts/run.sh` before the first baseline run.

## Open decisions for the owner

1. Backend: self-hosted (as planned) or a hosted service such as Supabase? Hosted needs an account and secrets.
2. OAuth providers to show in admin settings (for example Google and Apple), or a generic provider slot only?
