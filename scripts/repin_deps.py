#!/usr/bin/env python3
"""Replace hand-typed dependency versions in <dir>/package.json with the version the registry reports.

Used by run.sh when `npm install` fails inside server/ (e.g. an old pin like better-sqlite3 8.x has no
prebuilt binary for the current Node and cannot compile). Pins become ^<latest>. Packages npm cannot find are
dropped so one invented name does not block the whole install. Prints one line per change.
Usage: repin_deps.py <dir>
"""
import json, pathlib, subprocess, sys

d = pathlib.Path(sys.argv[1]); f = d / "package.json"
try:
    pkg = json.loads(f.read_text())
except Exception as e:
    print("repin: package.json unreadable:", e); sys.exit(1)
changed = False
for sec in ("dependencies", "devDependencies"):
    for name, cur in list(pkg.get(sec, {}).items()):
        try:
            out = subprocess.run(["npm", "view", name, "version"], capture_output=True, text=True, timeout=60).stdout.split()
        except Exception:
            continue  # offline or timeout: leave the pin alone
        if not out:
            print(f"repin: {name} not found in registry, dropped"); pkg[sec].pop(name); changed = True; continue
        new = "^" + out[-1]
        if cur != new:
            print(f"repin: {name} {cur} -> {new}"); pkg[sec][name] = new; changed = True
if changed:
    f.write_text(json.dumps(pkg, indent=2) + "\n")
