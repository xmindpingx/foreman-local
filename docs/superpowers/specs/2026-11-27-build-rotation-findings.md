# Build rotation: Task 1 spike findings

Status: PARTIAL. CLI commands confirmed from --help on this machine. Out-of-quota messages NOT verified.

## Commands (confirmed with --help; no build started)

- Expo EAS (eas-cli 27.11.0 installed): `eas build -p ios|android --non-interactive` starts a build. Flags confirmed: `-p/--platform` (android|ios|all), `-e/--profile`, `--non-interactive`, `--json`.
- GitHub Actions (gh 2.46.0, logged in): `gh workflow run <workflow> -r <ref>` dispatches a workflow. Flags confirmed: `-r/--ref`, `-f/--raw-field`, `-F/--field`.
- Codemagic: CLI not installed on this machine. Command NOT verified.

## Out-of-quota messages

- Expo EAS: unverified. Needs an account with its free quota used up.
- Codemagic: unverified. Needs the CLI and an exhausted account.
- GitHub Actions: unverified. Needs exhausted minutes.

Consequence (ruling in the ledger): QUOTA_PATTERNS starts empty. Until verbatim messages are recorded here, the runner stops on every failure and never switches service. That is the safe default under the spec.

## Signing decision (owner answer, 2026-11-27)
- iOS signing credentials: EAS-managed only. Expo stores the iOS credentials and signs through EAS. Codemagic and GitHub macOS get no iOS signing.
- Consequence: Fastlane is not needed for signing under this choice, so the plan Task 6 lane (ios_upload) is superseded and not built. No Fastfile is written.
- Cost if wrong: if EAS is out of quota or its queue is too long, there is no iOS build fallback. Rotation for iOS then stops and reports the failure.
- Still open: the out-of-quota signal per service (Task 1 partial), and the EAS queue delay.

## Codemagic CLI check (2026-11-27)
- Installed with pip: codemagic-cli-tools 0.73.1 (venv at /tmp/cm-venv). Entry points confirmed by --help: codemagic-cli-tools, app-store-connect, keychain.
- app-store-connect subcommands confirmed: apps, builds, certificates, profiles, fetch-signing-files, publish, review-submissions and others. Its publish action needs macOS (xcrun altool).
- NOT confirmed: a command that triggers a Codemagic build. This package does not trigger builds. Build trigger stays unverified.
- Out-of-quota message for Codemagic: still NOT verified (needs an exhausted account).
