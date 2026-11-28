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
