#!/usr/bin/env python3
"""Print one short, gate-specific block for the local agent: the command, the skill to load, the usual fixes,
and only the first error lines from gate.out. Usage: gate_hint.py <run_dir> <GATE_NAME>"""
import json, pathlib, re, sys

HINTS = {
    "G1_install_app": ("npm ci", "expo-app-build-repair", ["Pinned version does not exist: replace with the version from `npm view <pkg> version`", "Missing peer dependency: `npx expo install <pkg>`"]),
    "G1_install_server": ("cd server && npm ci", "foreman-express-server", ["Only express in server/package.json; no sqlite3 or better-sqlite3", "Run `npm install express` inside server/ to create package-lock.json"]),
    "G2_typecheck": ("npx tsc --noEmit", "expo-app-build-repair", ["Fix the exact file:line named in the error", "Never delete tsconfig.json"]),
    "G3_web_bundle": ("npx expo export --platform web", "expo-app-build-repair", ["Missing react-dom or react-native-web: `npx expo install react-dom react-native-web`", "Run `npx expo install --fix`"]),
    "G4_ios_bundle": ("npx expo export --platform ios", "expo-app-build-repair", ["Unable to resolve react-native paths: `npx expo install --fix`", "Check app.json expo.platforms"]),
    "G5_android_bundle": ("npx expo export --platform android", "expo-app-build-repair", ["Unable to resolve module: check the import path named in the error", "Run `npx expo install --fix`"]),
    "G6_app_tests": ("npx jest", "react-native-testing", ["Preset: jest-expo in package.json", "Install a test import first: `npm install --save-dev <pkg>`"]),
    "G7_server_tests": ("node --test \"server/test/*.test.js\"", "foreman-express-server", ["Use app.listen(0) and server.address().port; never a fixed port", "Close the server in test.after"]),
    "G8_e2e": ("bash server/test/e2e.sh", "foreman-express-server", ["Every $VARIABLE used in e2e.sh must be assigned in that file", "The script must start the server, poll /health, POST /register and /login, and exit 0"]),
}

def first_error_lines(path, limit=12):
    try:
        text = pathlib.Path(path).read_text(errors="replace")
    except OSError:
        return ["(no gate output yet)"]
    lines = [l for l in text.splitlines() if re.search(r"error|Error|fail|✖|not found|Cannot|ECONN|Unexpected", l)]
    return [l[:200] for l in (lines[:limit] or text.splitlines()[-limit:])]

def main():
    run, gate = pathlib.Path(sys.argv[1]), sys.argv[2]
    cmd, skill, fixes = HINTS.get(gate, ("(unknown gate)", "expo-app-build-repair", []))
    print(f"GATE {gate}\nCOMMAND {cmd}\nLOAD FIRST {skill}")
    for f in fixes:
        print(f"FIX {f}")
    print("ERROR LINES:")
    for l in first_error_lines(run / "gate.out"):
        print("  " + l)

if __name__ == "__main__":
    main()
