# Build Rotation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pick the next build service in a fixed order, move on only when the current service reports its free quota is used up, and log every switch.

**Architecture:** Pure decision logic in `scripts/build_rotation.py` (order, failure classification, next-service choice, log writer). A runner in `scripts/build_rotate.py` calls each service's CLI through an injectable function so tests never start a real build. A spike (Task 1) comes first, because the out-of-quota messages and CLI commands are open items in the design.

**Tech Stack:** Python 3 standard library (`unittest`, `subprocess`, `json`), Expo EAS CLI, Codemagic, GitHub CLI (`gh`), Fastlane (macOS only).

**Spec:** docs/superpowers/specs/2026-11-27-build-rotation-design.md

## Global Constraints

- iOS order: expo-eas, codemagic, github-macos (copied from the spec).
- Android order: expo-eas, github-linux. Codemagic is never used for Android.
- Move to the next service only when the failure is classified as quota. Any other failure stops the run.
- Log file: runs/build-rotation.jsonl, one JSON object per line.
- Python standard library only.

## Review Focus

1. An out-of-quota message worded differently from the known patterns. Expected: the run stops and reports the message as unrecognized, not switches silently. Test: Task 2, `classify_failure` on unknown quota wording returns "other".
2. A transient network failure. Expected: the run stops and reports it; it does not switch service. Test: Task 4, `main` with a network-error result exits 1 and logs no switch.
3. Every service for a platform exhausted. Expected: exit 2 with the full history in the log, not a loop. Test: Task 4, `main` exits 2 after the last service.
4. Non-zero exit with empty output. Expected: classified as "other". Test: Task 2, `classify_failure("", 1)` returns "other".
5. Log directory missing or not writable. Expected: the error is raised before any build starts, so no switch goes unrecorded. Test: Task 3, `record_event` raises on a missing directory.

---

### Task 1: Spike: verify out-of-quota signals and CLI commands

**Files:**
- Create: docs/superpowers/specs/2026-11-27-build-rotation-findings.md

**Interfaces:**
- Consumes: nothing.
- Produces: the findings file. Task 2 copies its verbatim quota messages into QUOTA_PATTERNS. Task 4 copies its CLI commands into run_service.

- [ ] **Step 1: For each service, record the exact out-of-quota message and exit code.**

Use the service's own docs or an account where the free quota is used up. Expo EAS: `eas build` output when the free quota is used up. Codemagic: its CLI or API response for the same case. GitHub Actions: the `gh workflow run` or run-log output when minutes are exhausted. Record each message verbatim, with its source URL. If a message can't be verified, write "unverified" for that service.

- [ ] **Step 2: Record the CLI command that starts a build for each service, with its flags.**

Confirm each command with its `--help` output. Do not start a paid or quota-consuming build.

- [ ] **Step 3: Write the findings file and commit it.**

Commit: `git add docs/superpowers/specs/2026-11-27-build-rotation-findings.md && git commit -m "docs: build rotation spike findings"`

---

### Task 2: Decision logic (order, classification, next service)

**Files:**
- Create: scripts/build_rotation.py
- Create: tests/test_build_rotation.py

**Interfaces:**
- Produces:
  - `ORDER: dict[str, list[str]]` = `{"ios": ["expo-eas", "codemagic", "github-macos"], "android": ["expo-eas", "github-linux"]}`
  - `QUOTA_PATTERNS: list[str]`, the verbatim messages from the Task 1 findings
  - `classify_failure(output: str, exit_code: int) -> str`, returns "quota" or "other"
  - `next_service(platform: str, exhausted: set[str]) -> str | None`, the first service in ORDER[platform] not in `exhausted`, or None; raises `ValueError` for an unknown platform

- [ ] **Step 1: Write the failing tests.**

Test names and assertions:
- `test_order_matches_spec`: ORDER["ios"] equals the iOS list, ORDER["android"] equals the Android list.
- `test_next_service_starts_at_first`: next_service("ios", set()) == "expo-eas".
- `test_next_service_skips_exhausted`: next_service("ios", {"expo-eas"}) == "codemagic".
- `test_next_service_none_when_all_exhausted`: next_service("android", {"expo-eas", "github-linux"}) is None.
- `test_unknown_platform_raises`: next_service("windows", set()) raises ValueError.
- `test_empty_output_is_other`: classify_failure("", 1) == "other".
- `test_unknown_quota_wording_is_other`: classify_failure("some new message", 1) == "other".
- `test_known_quota_message_is_quota`: classify_failure(<first QUOTA_PATTERNS entry>, 1) == "quota".

- [ ] **Step 2: Run the tests to verify they fail.**

Run: `python3 -m unittest tests.test_build_rotation -v`
Expected: FAIL with ImportError or AttributeError (module not built yet).

- [ ] **Step 3: Implement ORDER, QUOTA_PATTERNS, classify_failure, and next_service in scripts/build_rotation.py.**

Use `in` checks against QUOTA_PATTERNS for classification. Fill QUOTA_PATTERNS from the Task 1 findings. Use a set difference in next_service. Raise ValueError on an unknown platform.

- [ ] **Step 4: Run the tests to verify they pass.**

Run: `python3 -m unittest tests.test_build_rotation -v`
Expected: all 8 tests PASS.

- [ ] **Step 5: Commit.**

Commit: `git add scripts/build_rotation.py tests/test_build_rotation.py && git commit -m "build rotation: order, failure classification, next service"`

---

### Task 3: Switch log writer

**Files:**
- Modify: scripts/build_rotation.py
- Modify: tests/test_build_rotation.py

**Interfaces:**
- Consumes: nothing new.
- Produces: `record_event(log_path: Path, platform: str, service: str, event: str, reason: str) -> None`. `event` is one of "start", "quota", "done", "stop". Each call appends one JSON line with keys time (ISO 8601), platform, service, event, reason.

- [ ] **Step 1: Write the failing tests.**

- `test_record_event_appends_one_line`: after one call, the file has exactly one line, and json.loads of that line has event == "start" and platform == "ios".
- `test_record_event_raises_on_missing_directory`: record_event on a path whose parent does not exist raises FileNotFoundError.

- [ ] **Step 2: Run the tests to verify they fail.**

Run: `python3 -m unittest tests.test_build_rotation -v`
Expected: the 2 new tests FAIL.

- [ ] **Step 3: Implement record_event.**

Open the file in append mode and write one `json.dumps` line. Do not catch exceptions, so the caller sees the error.

- [ ] **Step 4: Run the tests to verify they pass.**

Run: `python3 -m unittest tests.test_build_rotation -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit.**

Commit: `git add scripts/build_rotation.py tests/test_build_rotation.py && git commit -m "build rotation: switch log writer"`

---

### Task 4: Runner loop with injectable service calls

**Files:**
- Create: scripts/build_rotate.py
- Create: tests/test_build_rotate.py

**Interfaces:**
- Consumes: `next_service`, `classify_failure`, `record_event` from Tasks 2 and 3.
- Produces:
  - `run_service(service: str, platform: str) -> tuple[int, str]`. Runs the service's CLI command from the Task 1 findings and returns (exit code, combined output).
  - `main(platform: str, runner, log_path: Path) -> int`. `runner` has the signature of `run_service`. Returns 0 on success, 1 on a non-quota failure, 2 when every service is exhausted.

- [ ] **Step 1: Write the failing tests, with a fake runner passed to main.**

- `test_quota_then_success_switches_once`: the fake runner returns (1, <first QUOTA_PATTERNS entry>) for "expo-eas" and (0, "ok") for "codemagic". main("ios", fake, tmp_log) == 0. The log has a "quota" event for expo-eas and a "done" event for codemagic.
- `test_network_failure_does_not_switch`: the fake runner returns (1, "network timeout") for "expo-eas". main("ios", fake, tmp_log) == 1. The log has one "stop" event and no "quota" event. The runner was called only once.
- `test_all_exhausted_exits_2`: every call returns (1, <first QUOTA_PATTERNS entry>). main("android", fake, tmp_log) == 2. The log ends with a "stop" event.

- [ ] **Step 2: Run the tests to verify they fail.**

Run: `python3 -m unittest tests.test_build_rotate -v`
Expected: FAIL with ImportError.

- [ ] **Step 3: Implement main and run_service.**

`main` loops: call next_service with the exhausted set. If it returns None, record "stop" and return 2. Record "start". Call the runner. On exit code 0, record "done" and return 0. Otherwise classify: "quota" adds the service to the exhausted set and records "quota"; "other" records "stop" with the output's first line as the reason and returns 1. `run_service` uses `subprocess.run` with the Task 1 commands and returns (returncode, stdout + stderr).

- [ ] **Step 4: Run the tests to verify they pass.**

Run: `python3 -m unittest tests.test_build_rotate -v`
Expected: all 3 tests PASS.

- [ ] **Step 5: Commit.**

Commit: `git add scripts/build_rotate.py tests/test_build_rotate.py && git commit -m "build rotation: runner loop with injectable service calls"`

---

### Task 5: Dry-run command line

**Files:**
- Modify: scripts/build_rotate.py
- Modify: tests/test_build_rotate.py

**Interfaces:**
- Consumes: `main` from Task 4.
- Produces: a command line `python3 scripts/build_rotate.py --platform {ios,android} [--dry-run]`. With `--dry-run`, it prints the order for the platform and writes a "start" and then a "stop" event with reason "dry run"; it does not call run_service.

- [ ] **Step 1: Write the failing test.**

`test_dry_run_prints_order_and_does_not_build`: call the dry-run entry point with a runner that raises AssertionError if called. Exit code 0. Output contains "expo-eas" before "codemagic" for iOS.

- [ ] **Step 2: Run the test to verify it fails.**

Run: `python3 -m unittest tests.test_build_rotate -v`
Expected: FAIL.

- [ ] **Step 3: Implement argparse and the dry-run branch.**

- [ ] **Step 4: Run the test to verify it passes.**

Run: `python3 -m unittest discover -s tests -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit.**

Commit: `git add scripts/build_rotate.py tests/test_build_rotate.py && git commit -m "build rotation: dry-run command line"`

---

### Task 6: Fastlane lane for the macOS runner (BLOCKED)

**Files:**
- Create: fastlane/Fastfile

**Interfaces:**
- Consumes: the iOS macOS runner from Task 1.
- Produces: a lane `ios_upload` that signs and uploads to TestFlight.

**Blocked until:** the signing-credential storage for each service is decided (design open item). Do not start this task until that is recorded in the findings file.

- [ ] **Step 1: Once unblocked, write the Fastfile with the `ios_upload` lane.**
- [ ] **Step 2: Verify on a macOS runner with `fastlane lanes`.** Expected: `ios_upload` is listed. This cannot run on the Linux machine.
- [ ] **Step 3: Commit.**

---

## Self-Review

- Spec coverage: order (Task 2), quota-only switching (Tasks 2 and 4), log (Task 3), Fastlane on the macOS runner (Task 6, blocked), open items (Task 1 and Task 6 block).
- Type consistency: ORDER, QUOTA_PATTERNS, classify_failure, next_service, record_event, run_service and main are each defined once and used with the same names.
- Review Focus lines each map to a named test in Tasks 2, 3 and 4.
