#!/usr/bin/env bash
# ForeManLocal launcher. Holds the shared GPU lock (GOD_MODE/tools/gpu_lock.py) while OpenCode runs.
#   scripts/run.sh                  interactive TUI (pick foreman-local in the UI). The lock holder is this shell's PID.
#   scripts/run.sh --auto [slug]    unattended run in a fresh folder runs/<app-slug>-<variation>-<time>/ (runs/<task>-<time>/ without an app name).
#                                   Plan, then one gate at a time; the jury's verdict decides PASS or FAIL, not OpenCode's exit code.
#                                   The slug must match data/task.json, or the run is refused.
#   scripts/run.sh --resume <run folder> [GATE ...]   skip the plan and rerun only the named gates (default: those that still fail) in that folder, then the jury.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
GPU_LOCK_TOOL="${GPU_LOCK_TOOL:-$HOME/projects/GOD_MODE/tools/gpu_lock.py}"

# npm 11 rejects project installs when allow-scripts comes from ~/.npmrc or from npm_config_* variables leaked
# by an npx parent (EALLOWSCRIPTS). Give the agent and the jury a clean npm environment; ~/.npmrc is left untouched.
for v in $(env | grep -i '^npm_' | cut -d= -f1); do unset "$v"; done
export NPM_CONFIG_USERCONFIG=/dev/null

MODE=interactive
SLUG=""
RESUME=""   # --resume <run folder> [GATE ...]: skip the plan, reuse that folder, and give the agent only the named gates (default: every gate that fails)
ONLY=""
if [ "${1:-}" = "--auto" ]; then
  MODE=auto
  SLUG="${2:-}"
elif [ "${1:-}" = "--resume" ]; then
  MODE=auto
  RESUME="$(cd "${2:?usage: run.sh --resume <run folder> [GATE ...]}" && pwd)"
  shift 2
  ONLY="$*"
fi

TASK="$(python3 -c 'import json; print(json.load(open("data/task.json"))["task"])')"
if [ -n "$SLUG" ] && [ "$SLUG" != "$TASK" ]; then
  echo "task '$SLUG' does not match data/task.json ('$TASK'); refusing to run" >&2
  exit 2
fi

python3 scripts/apply_overrides.py
# Counted tries per gate come from the task (gate_tries, 1 to 5; default 3). Off-track replies count as tries too.
GATE_TRIES="$(python3 -c 'import json; print(min(5, max(1, int(json.load(open("data/task.json")).get("gate_tries", 3)))))')"
# Harness options from the wizard (data/task.json). Tasks written before these existed keep the old defaults.
eval "$(python3 -c 'import json; t = json.load(open("data/task.json")); print("TASK_OFFTRACK=%d" % int(t.get("offtrack_secs", 5))); print("TASK_FALLBACK=%d" % (1 if t.get("harness_fallback", True) else 0)); print("TASK_DECISION_LOG=%d" % (1 if t.get("decision_log", True) else 0)); print("TASK_AUTONOMY=%d" % (1 if t.get("overnight_autonomy", True) else 0))')"
# The agent that does phases 2 and 3 (build and fix). foreman-local (FM_architect) is the default because it makes
# real tool calls; FM_coder printed tool calls as plain JSON text on 2026-11-27 and built nothing.
# The jury credits the model of that agent, read from the generated OpenCode config.
BUILD_AGENT="${BUILD_AGENT:-foreman-local}"
FM_MODEL="$(BUILD_AGENT="$BUILD_AGENT" python3 -c 'import json, os; print(json.load(open(".opencode/opencode.json"))["agents"][os.environ["BUILD_AGENT"]]["model"].split("/", 1)[-1])')"
export FM_MODEL
echo "jury verdicts attributed to: $FM_MODEL"
# The background OpenCode service caches config; reload so the regenerated file takes effect.
opencode reload >/dev/null 2>&1 || echo "warning: opencode reload failed; config may be stale" >&2
# brain_prompt: every model prompt gets the SPEC (wizard goal, features, add-ons, constraints, acceptance criteria)
# and, when the decision log is on, the brain (standing rules, avoid list, fixes) first.
# Defined at top level so the plan phase and every gate try use it, including on a resumed run.
brain_prompt() {
  local spec brain=""
  spec="$(python3 "$ROOT/scripts/spec_brief.py" "$RUN_DIR/data/task.json" "$RUN_DIR" 2>/dev/null || echo "SPEC: (unavailable)")"
  if [ "$TASK_DECISION_LOG" = 1 ] && [ -f "$ROOT/docs/decisions/model-brain.md" ]; then
    brain="BEFORE ANY DECISION: read the brain below first. Apply its Standing rules and do nothing listed under Avoid. If a fix in it matches your problem, use that fix before inventing one."$'\n\n'"$(cat "$ROOT/docs/decisions/model-brain.md")"$'\n\n'
  fi
  printf '%s%s\n\nTASK:\n%s' "$brain" "$spec" "$1"
}

if [ "$MODE" = auto ]; then
  if ! python3 scripts/fallback.py check > /tmp/fm_fallback.json; then
    echo "local model unavailable; run stopped (see /tmp/fm_fallback.json)" >&2
    cat /tmp/fm_fallback.json >&2
    exit 3
  fi
fi

HAVE_LOCK=0
if [ -f "$GPU_LOCK_TOOL" ]; then
  HAVE_LOCK=1
else
  echo "warning: $GPU_LOCK_TOOL not found; running without the GPU lock" >&2
fi

HOLD_PID=""
release() {
  if [ "$HAVE_LOCK" = 1 ] && [ -n "$HOLD_PID" ]; then
    python3 "$GPU_LOCK_TOOL" release --pid "$HOLD_PID" >/dev/null 2>&1 || true
  fi
}
trap release EXIT

if [ "$MODE" = auto ]; then
  if [ -n "$RESUME" ]; then
    RUN_DIR="$RESUME"
    echo "resuming $RUN_DIR${ONLY:+ (gates: $ONLY)}"
  else
    RUN_PREFIX="$(python3 "$ROOT/scripts/app_identity.py" --prefix "$ROOT/data/task.json" 2>/dev/null || echo "$TASK")"
    RUN_DIR="$ROOT/runs/${RUN_PREFIX}-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$RUN_DIR/data"
    # The generated OpenCode config travels with the run, so the agent, providers and policies are the same.
    cp -r "$ROOT/.opencode" "$ROOT/opencode.json" "$RUN_DIR/"
    cp "$ROOT/data/task.json" "$RUN_DIR/data/task.json"
  fi
  if [ "$HAVE_LOCK" = 1 ]; then
    if ! python3 "$GPU_LOCK_TOOL" acquire --pid "$$" --task "$TASK" --holder ForeManLocal >/dev/null; then
      echo "GPU lock not acquired (another run may hold it); stopping" >&2
      exit 3
    fi
    HOLD_PID="$$"
  fi
  cd "$RUN_DIR"
  ev() { python3 "$ROOT/scripts/notify.py" event "$RUN_DIR" "$1" "$2" "$3" >/dev/null 2>&1 || true; }  # ev <kind> <level info|warn|error|done> <message>; warn, error and done also push
  ev run info "run started: $TASK${RESUME:+ (resume)}"
  is_pkg_template() { case "$1" in expo-default|expo-sqlite-starter-template) return 0 ;; esac; return 1; }
  # Scaffold: when the wizard chose the Expo default template, copy the official template into this folder once
  # (Expo Router, no login, no database), then install its dependencies so npm ci works for the install gate.
  # Runs before the plan so the architect sees package.json. Skipped on resume, where package.json already exists.
  has_server_gates() { python3 -c 'import json, sys; c = json.load(open("data/task.json")).get("checks") or {}; sys.exit(0 if any(k in c for k in ("G1_install_server", "G7_server_tests", "G8_e2e")) else 1)'; }
  if [ "$(python3 -c 'import json; print(json.load(open("data/task.json")).get("boilerplate") or "")')" = "expo-default" ] && [ ! -f package.json ]; then
    SCAFFOLD_TMP="$(mktemp -d)"
    if ( cd "$SCAFFOLD_TMP" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null NPM_CONFIG_FUND=false timeout 600 npx --yes create-expo-app@latest app --template default@sdk-55 --no-install --yes > scaffold.log 2>&1 ) \
       && (cd "$SCAFFOLD_TMP/app" && tar --exclude=./.git -cf - .) | (cd "$RUN_DIR" && tar -xf -) \
       && (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null NPM_CONFIG_FUND=false timeout 900 npm install > scaffold-install.log 2>&1); then
      ev run info "scaffolded the Expo default template and installed it"
      rm -rf "$SCAFFOLD_TMP"
    else
      ev run error "scaffolding the Expo default template failed (see $SCAFFOLD_TMP/scaffold.log)"
      echo "scaffold failed; log: $SCAFFOLD_TMP/scaffold.log"
      exit 1
    fi
  fi
  # The expo-sqlite starter is copied from templates/ (no network scaffold), then installed. Same install step as above.
  if [ "$(python3 -c 'import json; print(json.load(open("data/task.json")).get("boilerplate") or "")')" = "expo-sqlite-starter-template" ] && [ ! -f package.json ]; then
    if (cd "$ROOT/templates/expo-sqlite-starter-template" && tar --exclude=./node_modules --exclude=./dist --exclude=./.expo -cf - .) | (cd "$RUN_DIR" && tar -xf -) \
       && (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null NPM_CONFIG_FUND=false timeout 900 npm install > scaffold-install.log 2>&1); then
      ev run info "copied the expo-sqlite starter template and installed it"
    else
      ev run error "copying the expo-sqlite starter template failed (see $RUN_DIR/scaffold-install.log)"
      echo "scaffold failed; log: $RUN_DIR/scaffold-install.log"
      exit 1
    fi
  fi
  # The wizard's app name goes into the generated app (app.json name and slug, package.json name). No-op without app_name.
  python3 "$ROOT/scripts/app_identity.py" "$RUN_DIR" "$RUN_DIR/data/task.json" || ev run warn "could not apply the app name"
  # The chosen add-ons are copied in and their packages installed, before the plan is written.
  python3 "$ROOT/scripts/apply_addons.py" "$RUN_DIR" "$RUN_DIR/data/task.json" || ev run warn "could not apply the add-ons; see data/addons-applied.json"
  # Phase 1: the architect (foreman-local, FM_architect) writes the plan only. The plan is checked
  # (scripts/check_plan.py) and sent back up to 2 times with the list of problems.
  if [ -z "$RESUME" ]; then
  PLAN_FILES="package.json tsconfig.json app.json"  # the server files are added below only when a server gate is chosen
  if has_server_gates; then
    PLAN_FILES="$PLAN_FILES server/package.json server/test/e2e.sh"
  fi
  GATES="$(python3 -c 'import json; print(" ".join(json.load(open("data/task.json"))["checks"]))')"
  ADDON_BRIEF="$(python3 "$ROOT/scripts/addons.py" --brief "$RUN_DIR/data/task.json" 2>/dev/null || true) $(python3 "$ROOT/scripts/wizard_flow.py" --brief "$RUN_DIR/data/task.json" 2>/dev/null || true) $(python3 "$ROOT/scripts/search_fallback.py" --brief "$RUN_DIR/data/task.json" 2>/dev/null || true)"
  # The harness writes plan.md from a fixed skeleton. The architect writes only data/steps.md (numbered steps).
  PLAN_MSG="Read data/task.json. Write data/steps.md containing only 8 to 15 numbered build steps for this spec. Each step names the exact files it creates or edits and the command to run after it. Step 1 must run 'npm view expo version' and use that real version. Step 2 creates package.json. Later steps run 'npm install' to create package-lock.json before any 'npm ci' step, because npm ci fails without a lockfile. $ADDON_BRIEF Create server/package.json and run 'cd server && npm install' before any server 'npm ci'. Never use global installs (npm install -g) or anything outside this run folder. Nothing else in the file. Write it with the write tool, then stop. Do not ask questions. Do not write product code in this phase. Do not write any other file."
  if ! has_server_gates; then
    PLAN_MSG="Read data/task.json. Write data/steps.md containing only 6 to 10 numbered build steps for a hello-world Expo app (the official default template is already copied into this folder). Each step names the exact files it edits and the command to run after it. Step 1 must read the expo version already pinned in package.json (the template pins it: use that version; do not run npm view and do not pick a newer one). Later steps run 'npm install' to refresh package-lock.json before any 'npm ci' step, and run the gate commands in data/task.json. No login, no registration, no database, no server. $ADDON_BRIEF Never use global installs or anything outside this run folder. Nothing else in the file. Write it with the write tool, then stop. Do not ask questions. Do not write product code in this phase. Do not write any other file."
  fi
  PLAN_MSG="$(brain_prompt "$PLAN_MSG")"  # the architect decides the plan, so the brain comes first
  for plan_try in 1 2 3; do
    echo "phase 1: plan (try $plan_try)"
    opencode run --auto --archived --agent foreman-local --title "$TASK-plan" "$PLAN_MSG" \
      > "$RUN_DIR/plan-$plan_try.log" 2>&1 || true
    python3 "$ROOT/scripts/plan_template.py" "$RUN_DIR/data/task.json" "$RUN_DIR/data/steps.md" > "$RUN_DIR/data/plan.md"
    if python3 "$ROOT/scripts/check_plan.py" "$RUN_DIR/data/plan.md" $PLAN_FILES $GATES > "$RUN_DIR/plan-check.txt" 2>&1; then
      echo "plan accepted"
      ev plan info "plan accepted on try $plan_try"
      break
    fi
    echo "plan rejected:"; cat "$RUN_DIR/plan-check.txt"
    PLAN_MSG="data/steps.md was rejected by the checker. Rewrite data/steps.md with only numbered steps. Fix these problems: $(tr '\n' ';' < "$RUN_DIR/plan-check.txt"). Keep the three sections '## Files', '## Steps', '## Tests'. Real content only. Do not ask questions. Write the file with the write tool, then stop."
  done
  fi
  # Phase 2: one gate at a time. For each gate in the task's checks map (in order): if the command already
  # passes, move on; otherwise tell the build agent ($BUILD_AGENT) to make only that gate pass, then re-run the
  # command. Up to 3 tries per gate. Two rounds over all gates, then the jury issues the one verdict for the run.
  GATE_LIST="$RUN_DIR/data/gates.tsv"
  python3 -c '
import json, sys
for name, cmd in json.load(open(sys.argv[1]))["checks"].items():
    print(name + "\t" + cmd.replace("\n", " "))' "$RUN_DIR/data/task.json" > "$GATE_LIST"
  if [ -n "$ONLY" ]; then  # resume with named gates: only those get agent tries (the jury still checks every gate)
    grep -E "^($(echo "$ONLY" | tr ' ' '|'))"$'\t' "$GATE_LIST" > "$GATE_LIST.only" || true
    [ -s "$GATE_LIST.only" ] || { echo "no gate matches: $ONLY" >&2; exit 2; }
    mv "$GATE_LIST.only" "$GATE_LIST"
  fi
  if is_pkg_template "$(python3 -c 'import json; print(json.load(open("data/task.json")).get("boilerplate") or "")')" && [ -f package.json ]; then
    # the official template pins the expo its SDK was built for; keep that version (npm view returns a newer major the template does not match)
    EXPO_VER="$(python3 -c 'import json; print(json.load(open("package.json"))["dependencies"]["expo"].lstrip("~^"))' 2>/dev/null || true)"
  else
    EXPO_VER="$(env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 60 npm view expo version 2>/dev/null | tail -n 1)"
  fi
  fix_json() {  # the agent's write tool sometimes leaves literal backslash-n instead of newlines; repair only when that makes it parse
    python3 - "$RUN_DIR" "${EXPO_VER:-}" <<'PY'
import json, pathlib, re, sys
root = pathlib.Path(sys.argv[1])
if len(sys.argv) > 2 and sys.argv[2] and not (root / "package.json").exists():  # the agent kept ending its turns with questions and never wrote the root package.json: boilerplate skeleton, the dependency repair fills in react and the rest
    (root / "package.json").write_text(json.dumps({"name": "app", "version": "1.0.0", "main": "node_modules/expo/AppEntry.js", "scripts": {"start": "expo start"}, "dependencies": {"expo": "^" + sys.argv[2]}}, indent=2) + "\n")
for rel in ("package.json", "app.json", "tsconfig.json", "server/package.json"):
    f = root / rel
    if not f.is_file():
        continue
    t = f.read_text()
    if not t.strip() and rel == "server/package.json":
        f.write_text('{"name": "server", "version": "1.0.0", "private": true, "main": "index.js", "scripts": {"test": "node --test test"}, "dependencies": {}}\n')
        continue
    try:
        d0 = json.loads(t)
        if isinstance(d0, dict):  # node built-ins (node:test, fs, path...) are not npm packages; the agent lists them as dependencies and npm ci rejects the names
            builtins = {"assert", "fs", "path", "http", "https", "crypto", "os", "util", "events", "stream", "url", "child_process", "buffer", "net", "zlib", "readline"}
            chg = False
            for sec in ("dependencies", "devDependencies"):
                for k in [k for k in d0.get(sec, {}) if k.startswith("node:") or k in builtins]:
                    d0[sec].pop(k)
                    chg = True
            if chg:
                f.write_text(json.dumps(d0, indent=2) + "\n")
        continue
    except Exception:
        pass
    try:  # shell leftovers after the closing brace (a heredoc terminator plus commands): keep the first JSON object
        obj, end = json.JSONDecoder().raw_decode(t.lstrip())
        if isinstance(obj, dict):
            f.write_text(json.dumps(obj, indent=2) + "\n")
            continue
    except Exception:
        pass
    names = [x.strip() for x in t.splitlines() if x.strip()]
    if rel == "server/package.json" and names and all(re.fullmatch(r"(@[a-z0-9._-]+/)?[a-z0-9][a-z0-9._-]*", n) for n in names):  # the agent overwrote it with a bare package list: rebuild it with those as dependencies
        f.write_text(json.dumps({"name": "server", "version": "1.0.0", "private": True, "main": "index.js", "scripts": {"test": "node --test test"}, "dependencies": {n: "latest" for n in names}}, indent=2) + "\n")
        continue
    fixed = t.replace("\\n", "\n").replace('\\"', '"')
    ok = False
    for cand in (fixed, fixed.rstrip() + "}" * max(0, fixed.count("{") - fixed.count("}"))):
        try:
            json.loads(cand)
            fixed, ok = cand, True
            break
        except Exception:
            pass
    if ok:
        f.write_text(fixed)
    elif rel == "server/package.json":  # not JSON in any recoverable form (the agent wrote JavaScript into it): start from the skeleton so the gate can run
        f.write_text('{"name": "server", "version": "1.0.0", "private": true, "main": "index.js", "scripts": {"test": "node --test test"}, "dependencies": {}}\n')
srv = root / "server"
if srv.is_dir():
    if not (srv / "package.json").exists():
        (srv / "package.json").write_text('{"name": "server", "version": "1.0.0", "private": true, "main": "index.js", "scripts": {"test": "node --test test"}, "dependencies": {}}\n')
    if (srv / "test.js").is_file() and (srv / "test").is_dir():  # a test.js beside server/test shadows the directory for node --test server/test
        (srv / "test.js").unlink()
PY
  }
  fix_main() {  # root main must resolve for expo; the agent leaves npm's default index.js behind
    python3 - "$RUN_DIR" <<'PY2'
import json, pathlib, sys
r = pathlib.Path(sys.argv[1]); f = r / "package.json"
try:
    d = json.loads(f.read_text())
except Exception:
    sys.exit(0)
m = d.get("main")
if (not m or not (r / m).exists()) and "expo" in d.get("dependencies", {}):
    d["main"] = "node_modules/expo/AppEntry.js"
    f.write_text(json.dumps(d, indent=2) + "\n")
# test/babel config the agent kept getting wrong (it wrote a .babelrc naming presets that are not installed)
deps = {**d.get("dependencies", {}), **d.get("devDependencies", {})}
if "jest-expo" in deps:
    b = r / ".babelrc"
    if b.exists() and ("preset-env" in b.read_text() or "metro-react-native" in b.read_text()):
        b.unlink()
    bc = r / "babel.config.js"  # expo supplies its own babel preset; a config naming it breaks resolution
    if bc.exists() and "babel-preset-expo" in bc.read_text() and not (r / "node_modules" / "babel-preset-expo").exists():
        bc.unlink()
    if "jest" not in d and not list(r.glob("jest.config.*")):
        d["jest"] = {"preset": "jest-expo"}
        f.write_text(json.dumps(d, indent=2) + "\n")
    j = d.get("jest")  # server tests run under node --test (G7); the app's jest must not pick them up
    if isinstance(j, dict):
        ig = j.setdefault("testPathIgnorePatterns", ["/node_modules/"])
        if "<rootDir>/server/" not in ig:
            ig.append("<rootDir>/server/")
            f.write_text(json.dumps(d, indent=2) + "\n")
# bare boilerplate the agent kept failing to write: only when the file does not exist at all
a = r / "app.json"
if "expo" in d.get("dependencies", {}) and not a.exists():
    a.write_text(json.dumps({"expo": {"name": "app", "slug": "app", "version": "1.0.0", "platforms": ["ios", "android", "web"]}}, indent=2) + "\n")
if "expo" in d.get("dependencies", {}) and not (r / "App.js").exists():
    (r / "App.js").write_text("import React from 'react';\nimport { Text, View } from 'react-native';\n\nexport default function App() {\n  return (\n    <View>\n      <Text>App</Text>\n    </View>\n  );\n}\n")
PY2
  }
  repair_install() {  # npm install; when a hand-typed version does not exist (ETARGET) drop that package and retry, then let expo pick the matching versions
    local i pkg
    for i in 1 2 3 4 5; do
      (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null CI=1 timeout 900 npm install --no-audit --no-fund < /dev/null) > "$RUN_DIR/repair-npm.log" 2>&1 && break
      cat "$RUN_DIR/repair-npm.log"
      pkg="$(grep -o 'No matching version found for [^ ]*' "$RUN_DIR/repair-npm.log" | head -n 1 | sed 's/No matching version found for //; s/@[^@]*$//')"
      [ -z "$pkg" ] && return 1
      echo "dropping package with no matching version: $pkg"
      python3 - "$RUN_DIR" "$pkg" <<'PY4'
import json, pathlib, sys
f = pathlib.Path(sys.argv[1]) / "package.json"
d = json.loads(f.read_text())
for sec in ("dependencies", "devDependencies"):
    d.get(sec, {}).pop(sys.argv[2], None)
f.write_text(json.dumps(d, indent=2) + "\n")
PY4
    done
    (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null CI=1 EXPO_OFFLINE=1 timeout 900 npx expo install react react-dom react-native react-native-web jest jest-expo < /dev/null)
  }
  fix_react() {  # react and react-dom must be the same version; a mismatch causes "Minified React error #527"
    if python3 "$ROOT/scripts/react_check.py" "$RUN_DIR" > "$RUN_DIR/react-check.log" 2>&1; then return 0; fi
    local rv
    rv="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1] + "/package.json"))["dependencies"]["react-dom"].lstrip("^~"))' "$RUN_DIR" 2>/dev/null)" || return 0
    [ -n "$rv" ] || return 0
    ev run info "react mismatch ($(tr '\n' ' ' < "$RUN_DIR/react-check.log")): pinning react and react-dom to $rv"
    (cd "$RUN_DIR" && for npmv in $(env | grep -o '^npm_[^=]*'); do unset "$npmv"; done; NPM_CONFIG_USERCONFIG=/dev/null CI=1 EXPO_OFFLINE=1 timeout 900 npx expo install "react@$rv" "react-dom@$rv" < /dev/null) > "$RUN_DIR/react-fix.log" 2>&1 || true
  }
  ensure_locks() {
    fix_json  # mechanical step the agent kept skipping: make a lockfile where package.json exists without one
    fix_react  # the web export fails with React #527 when react and react-dom differ
    python3 "$ROOT/scripts/norm_server.py" "$RUN_DIR" 2>/dev/null || true  # unescape literal \n server files, .cjs/.mjs tests -> .js
    python3 - "$RUN_DIR" <<'PY5'
import json, pathlib, shutil, sys
r = pathlib.Path(sys.argv[1]); f = r / "package.json"; good = r / ".pkg-good.json"
try:
    ok = "expo" in json.loads(f.read_text()).get("dependencies", {})
except Exception:
    ok = False
if ok:
    shutil.copyfile(f, good)  # last known good root package.json
elif good.exists():  # the agent overwrote it with a stub that has no expo dependency: restore the last good copy
    shutil.copyfile(good, f)
PY5
    local d
    for d in "$RUN_DIR" "$RUN_DIR/server"; do
      if [ -f "$d/package.json" ] && { [ ! -f "$d/package-lock.json" ] \
          || { [ "$d" != "$RUN_DIR" ] && ! (cd "$d" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 120 npm ci --dry-run --no-audit --no-fund < /dev/null > /dev/null 2>&1); }; }; then
        (cd "$d" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 600 npm install --no-audit --no-fund < /dev/null) \
          > "$RUN_DIR/lock-$(basename "$d").log" 2>&1 \
          || { [ "$d" != "$RUN_DIR" ] && python3 "$ROOT/scripts/repin_deps.py" "$d" >> "$RUN_DIR/lock-$(basename "$d").log" 2>&1 \
               && (cd "$d" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 600 npm install --no-audit --no-fund < /dev/null) \
                    >> "$RUN_DIR/lock-$(basename "$d").log" 2>&1; } || true  # server only: stale hand-typed pins (better-sqlite3 8.x has no Node 24 build) -> re-pin to registry versions, retry once
      fi
    done
    # root install can fail on conflicting hand-pinned versions (ERESOLVE) that no retry fixes; repair once
    # re-run (max 3 times) when the agent rewrote package.json without react-dom / react-native-web or no lockfile exists
    local rn; rn=0; [ -f "$RUN_DIR/.deps-repaired" ] && rn="$(wc -l < "$RUN_DIR/.deps-repaired")"
    if [ -f "$RUN_DIR/package.json" ] && [ "$rn" -lt 3 ] && [ -n "$EXPO_VER" ] \
       && { [ ! -f "$RUN_DIR/package-lock.json" ] || ! grep -q '"react-dom"' "$RUN_DIR/package.json" || ! grep -q '"react-native-web"' "$RUN_DIR/package.json" \
            || ! (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 120 npm ci --dry-run --no-audit --no-fund < /dev/null > /dev/null 2>&1); }; then
      echo repair >> "$RUN_DIR/.deps-repaired"
      python3 - "$RUN_DIR" "$EXPO_VER" <<'PY'
import json, pathlib, sys
f = pathlib.Path(sys.argv[1]) / "package.json"
try:
    d = json.loads(f.read_text())
except Exception:
    sys.exit(0)
for sec in ("dependencies", "devDependencies"):
    for k in ("react", "react-native", "react-dom", "react-native-web", "jest", "jest-expo", "@types/react", "@types/react-native", "@types/react-dom", "@types/jest", "react-test-renderer"):
        d.get(sec, {}).pop(k, None)
d.setdefault("dependencies", {})["expo"] = "^" + sys.argv[2]
f.write_text(json.dumps(d, indent=2) + "\n")
PY
      repair_install > "$RUN_DIR/repair-deps.log" 2>&1 || true
    fi
    # babel-preset-expo must come from expo itself; a hand-added ^9 copy at the root breaks every bundle
    if [ -f "$RUN_DIR/package.json" ] && grep -q '"babel-preset-expo"' "$RUN_DIR/package.json"; then
      python3 - "$RUN_DIR" <<'PY3'
import json, pathlib, sys
f = pathlib.Path(sys.argv[1]) / "package.json"
try:
    d = json.loads(f.read_text())
except Exception:
    sys.exit(0)
for sec in ("dependencies", "devDependencies"):
    d.get(sec, {}).pop("babel-preset-expo", None)
f.write_text(json.dumps(d, indent=2) + "\n")
PY3
      (cd "$RUN_DIR" && env -u npm_config_userconfig NPM_CONFIG_USERCONFIG=/dev/null timeout 900 npm install --no-audit --no-fund < /dev/null) \
        > "$RUN_DIR/babel-preset-fix.log" 2>&1 || true
    fi
    fix_main
  }
  run_gate() {  # prints nothing; writes output to $RUN_DIR/gate.out; returns the command's exit code
    ensure_locks
    local rc
    local gt=900; case "$1" in *e2e.sh*) gt=240 ;; esac  # an e2e script that hangs on a dead server must not hold the run for 15 minutes
    (cd "$RUN_DIR" && EXPO_OFFLINE=1 timeout "$gt" bash -c "$1" < /dev/null) > "$RUN_DIR/gate.out" 2>&1; rc=$?
    local pp cwd  # kill node servers a gate left behind (cwd inside this run folder)
    for pp in /proc/[0-9]*; do
      cwd="$(readlink "$pp/cwd" 2>/dev/null)"
      case "$cwd" in "$RUN_DIR"|"$RUN_DIR"/*) case "$(tr '\0' ' ' < "$pp/cmdline" 2>/dev/null)" in node\ *) kill "${pp#/proc/}" 2>/dev/null ;; esac ;; esac
    done
    pkill -f "$RUN_DIR/node_modules/.bin/expo start" 2>/dev/null || true  # a gate script that launches a dev server must not leave it behind
    return $rc
  }
  gate_snapshot() {  # sha256 digest of the files under the run's server and __tests__ folders; shows whether a try changed anything
    local d dirs=()
    for d in "$RUN_DIR/server" "$RUN_DIR/__tests__"; do
      if [ -d "$d" ]; then dirs+=("$d"); fi
    done
    if [ "${#dirs[@]}" -eq 0 ]; then echo none; return 0; fi
    find "${dirs[@]}" -type f -not -path '*/node_modules/*' -not -name '*.log' | sort | xargs -r sha256sum | sha256sum || true
  }
  gate_lint() {  # prints LINT lines for the server test scripts (bash syntax, and $NAME used but never set); prints nothing when clean
    python3 - "$RUN_DIR" <<'PY' || true
import glob, os, re, subprocess, sys
run = sys.argv[1]
STD = {"PATH", "HOME", "PWD", "PPID", "PID", "USER", "SHELL"}
for f in sorted(glob.glob(os.path.join(run, "server", "test", "*.sh"))):
    rel = os.path.relpath(f, run)
    r = subprocess.run(["bash", "-n", f], capture_output=True, text=True)
    if r.returncode != 0:
        err = (r.stderr.strip().splitlines() or ["unknown error"])[0]
        print("LINT: %s syntax error: %s" % (rel, err))
    text = open(f, encoding="utf-8", errors="replace").read()
    seen = set()
    for line in text.splitlines():
        for m in re.finditer(r"\$\{?([A-Z][A-Z0-9_]*)\}?", line):
            name = m.group(1)
            if name in seen or name in STD:
                continue
            seen.add(name)
            assigned = re.search(r"^\s*(export\s+)?" + name + r"=", text, re.M) or re.search(r"^\s*read\b.*\b" + name + r"\b", text, re.M)
            if not assigned:
                print("LINT: %s uses $%s but never sets it: %s" % (rel, name, line.strip()))
PY
    return 0
  }
  OFFTRACK_PAT='would you like|could you (please )?provide|what would you like|if not, what|\.secrets|vercel_token|access token|credential'  # any off-track sign, checked after each try
  OFFTRACK_KILL_PAT='would you like|could you (please )?provide|what would you like|if not, what|do you want me to'  # only questions stop a try early; credential words appear in valid test output
  # Wizard 'Never stop to ask questions' off: questions no longer stop a try (pattern 'a^' can never match).
  [ "$TASK_AUTONOMY" = "1" ] || OFFTRACK_KILL_PAT='a^'
  OFFTRACK_SECS="${OFFTRACK_SECS:-$TASK_OFFTRACK}"
  run_try() {  # $1 = prompt, $2 = log file. One opencode try. A question phrase that stays in the newest output for OFFTRACK_SECS seconds stops the try (WATCH_KILLED=1).
    local pid now started=0
    WATCH_KILLED=0
    ( cd "$RUN_DIR" && exec env NPM_CONFIG_FUND=false NPM_CONFIG_UPDATE_NOTIFIER=false timeout 900 opencode run --auto --archived --agent "$BUILD_AGENT" --title "$TASK-$GNAME" "$(brain_prompt "$1")" < /dev/null ) > "$2" 2>&1 &
    pid=$!
    while kill -0 "$pid" 2>/dev/null; do
      sleep 1
      if [ -n "$(tail -c 2000 "$2" 2>/dev/null | grep -iE "$OFFTRACK_KILL_PAT" || true)" ]; then
        now="$(date +%s)"
        if [ "$started" -eq 0 ]; then started="$now"; fi
        if [ $((now - started)) -ge "$OFFTRACK_SECS" ]; then
          kill -TERM "$pid" 2>/dev/null || true
          sleep 2
          kill -KILL "$pid" 2>/dev/null || true
          WATCH_KILLED=1
          break
        fi
      else
        started=0
      fi
    done
    wait "$pid" 2>/dev/null || true
  }
  gate_issue() {  # $1 gate, $2 reason, $3 log file. Appends an open issue to the bug tracker so the run can move on
    mkdir -p "$ROOT/runs"
    python3 - "$ROOT/runs/bug-tracker.jsonl" "$RUN_DIR" "$1" "$2" "$3" <<'PY' || true
import json, sys, time
tracker, run, gate, reason, log = sys.argv[1:6]
rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "run": run, "gate": gate, "status": "open", "reason": reason, "log": log}
with open(tracker, "a", encoding="utf-8") as f:
    f.write(json.dumps(rec) + "\n")
PY
    echo "  [$1] ISSUE logged to bug-tracker.jsonl, moving on: $2"
    python3 "$ROOT/scripts/notify.py" event "$RUN_DIR" issue warn "$1: $2 (moved on, open bug)" >/dev/null 2>&1 || true
  }
  read_inbox() {  # prints each owner reply in RUN_DIR/inbox (oldest first) and moves it to inbox/done so it is sent once
    local d="$RUN_DIR/inbox" f
    [ -d "$d" ] || return 0
    mkdir -p "$d/done"
    for f in $(ls -1 "$d" 2>/dev/null | grep -E '^[0-9]+\.txt$' | sort); do
      cat "$d/$f"; echo
      mv "$d/$f" "$d/done/$f"
    done
  }
  for round in 1 2; do
    echo "round $round"
    while IFS=$'\t' read -r GNAME GCMD; do
      if run_gate "$GCMD"; then echo "  [$GNAME] already passes"; continue; fi
      COUNTED=0
      OFFTRACK=0
      OFF_STRIKES=0
      GATE_OK=0
      for try in 1 2 3 4 5; do
        [ "$COUNTED" -ge "$GATE_TRIES" ] && break
        REPLY_LINE=""
        if [ -f "$RUN_DIR/inbox/stop" ]; then mv "$RUN_DIR/inbox/stop" "$RUN_DIR/inbox/stop.done"; ev run error "stopped from the console before $GNAME try $try"; echo "STOPPED from the console"; exit 1; fi
        REPLY="$(read_inbox)"
        if [ -n "$REPLY" ]; then REPLY_LINE=$'\n'"Owner reply from the console (follow it; it overrides the plan where they conflict):"$'\n'"$REPLY"$'\n'; fi
        FILES="$(cd "$RUN_DIR" && find . -maxdepth 2 -type f -not -path './data*' -not -path './node_modules*' -not -path './.opencode*' -not -name '*.log' -not -name 'gate.out' | sort | head -40)"
        PREV=""
        if [ "$try" -gt 1 ]; then
          PREV="Your previous reply ended with: \"$(tail -c 400 "$RUN_DIR/gate-$GNAME-try$((try-1)).log" | iconv -c -f UTF-8 -t UTF-8 | tr -d '\033' | tr '\n' ' ')\". Nobody can answer questions here. Do not ask again: pick the first option yourself and create the files now."
        fi
        TAIL="$({ head -c 600 "$RUN_DIR/gate.out"; echo; echo '...'; tail -c 1400 "$RUN_DIR/gate.out"; } | iconv -c -f UTF-8 -t UTF-8)"
        LINTMSG="$(gate_lint)"
        LINTLINE=""
        if [ -n "$LINTMSG" ]; then LINTLINE=$'\n'"Fix these exact problems in the test script first: $LINTMSG"; fi
        GMSG="Gate $GNAME must pass. Its command, run from this folder, is: $GCMD
It currently fails with:
$TAIL$LINTLINE

Files in this folder right now:
$FILES
$PREV$REPLY_LINE
Before editing, load the skills expo-app-build-repair and expo-gap-fillers with the skill tool and follow them. Read data/task.json and data/plan.md for the spec. Make only this gate pass: create or edit the files it needs, then run the command yourself and fix errors until it exits 0. Do not break gates that already pass. For the server gates (G1_install_server, G7_server_tests, G8_e2e) first read /home/dad/projects/ForeManLocal/skills/foreman-express-server/SKILL.md with the read tool and follow it exactly (it is also installed as the skill foreman-express-server); for app test problems the skill file /home/dad/.agents/skills/react-native-testing/SKILL.md explains @testing-library/react-native. Fixed requirements for this app: the current Expo version is $EXPO_VER, use exactly that for expo (never an older one from memory); package.json must be valid JSON with real newlines (no backslash-n text) and its dependencies must include expo, react and react-native (versions from npm view, plus whatever the app imports), and the run must stay installable with npm ci; app.json must have expo.platforms set to [\"ios\",\"android\",\"web\"]; for web export also react-dom and react-native-web (install with npx expo install so versions match, then refresh package-lock.json); LAYOUT: the Expo app lives at the run folder root (root package.json, app.json, App.js, __tests__, jest config) and the root package.json must set "main" to "node_modules/expo/AppEntry.js" and have an App.js at the root exporting the App component; the server/ folder holds only the Express server, its own package.json (express, sqlite and similar) and server/test, and never Expo or React packages; app tests live in __tests__ or *.test.js files and run with npx jest (add jest and jest-expo as devDependencies and set the jest preset to jest-expo in package.json; do not create a babel config or .babelrc (expo supplies it); never add babel-preset-expo to package.json (expo already provides it); every package a test imports, such as @testing-library/react-native or react-test-renderer, must first be installed with npm install --save-dev <name>); the server needs server/test/*.test.js tests for node --test (written with require of node:test and node:assert, not mocha, chai or jest, and every other package a test needs installed in server/ first) and an executable server/test/e2e.sh written with the file Write tool (never with echo or a heredoc typed into a shell command) that: sets PORT=3199, runs PORT=3199 node server/index.js in the background (the server must listen on process.env.PORT when run directly), waits up to 20 seconds with curl -sf http://127.0.0.1:3199/health, POSTs JSON to /register and then /login with curl -sf -H 'Content-Type: application/json' -d '{"username":"u1","password":"p1"}', treats a non-zero curl exit as failure, does not use jq, kills the server on exit with trap, and exits 0 on success. After writing it, run chmod +x server/test/e2e.sh and bash server/test/e2e.sh yourself. Never scaffold the app into a subfolder (no create-expo-app or expo init with a folder name): every Expo app file goes directly in this folder root. If a subfolder such as expo-baseline/ already holds the app, move its contents up into this folder (replacing the placeholder package.json), delete that subfolder, then run npm install. Never append to a JSON file with echo or >>; rewrite the whole file so it stays valid JSON. Never type a package version from memory: add packages with npx expo install <name> (for Expo-related packages, including jest-expo) or npm install <name>, which pick versions that exist; a version that does not exist makes npm ci fail. Never pin react or react-native by hand: after installing expo, run npx expo install --fix in the run folder so react, react-native and every Expo package get the versions that match this SDK (an old react-native makes the iOS and Android bundles fail with Unable to resolve react-native/Libraries paths). After any dependency change, rerun npm install so package-lock.json matches, and finish by running npm ci in the run folder to confirm it still exits 0. If the error says a file or folder does not exist, create it first (mkdir -p, then write its files); running npm install somewhere else does not fix it. You are only done when you have run the exact gate command above, from this folder, and it exited 0. BACKEND: server/index.js must be a real Express app that listens on process.env.PORT or 3000 when run directly (node server/index.js) and exports the app with module.exports = { app } (call app.listen only when require.main === module) so tests can use it; unit tests in server/test must do const { app } = require('../index.js'), start it with const server = app.listen(0), read the port from server.address().port, call /health, /register and /login with fetch against that port, and close the server in an after() hook; a test must never fetch a hard-coded port such as 3000 and never assume a server is already running; the root package.json start script is expo start, which never exits, so server/test/e2e.sh must start the backend with node server/index.js in the background (save its PID), wait by polling with curl until it answers (max 20 seconds), run its curl checks with a JSON content type header, and stop the backend by that PID in a trap; never run npm run start or expo start there, never use pkill. Run every command in the foreground and wait for it to exit; never start a command in the background and wait for it (a background job leaves this run stuck until it times out), and test a server only through a script that starts it, checks it and stops it before exiting. The server (server/index.js) must be plain Node using express and better-sqlite3 or sqlite3: every package it imports or requires must be listed in server/package.json dependencies and installed with npm install inside server/ so that npm ci still works; it must read PORT from the environment (default 3000), answer GET /health with status 200 and JSON {\"status\":\"ok\"}, and implement POST /register and POST /login that store users in SQLite with hashed passwords and return real JSON (never placeholder text). Server tests (G7) are plain Node files named server/test/<name>.test.js using only the built-in runner: const test = require('node:test'); const assert = require('node:assert'); test('name', async () => { assert.strictEqual(1, 1); }); - the test callback's argument has no ok or plan method, and jest is not available there. Do not ask questions. Never run npm config commands or edit any file outside this run folder. Do not write a summary or a Next Actions list; stop when the command exits 0."
        case "$GNAME" in G1_install_app|G3_web_bundle|G6_app_tests)
          # App gates get their own short prompt: the app is a hello-world with no login, no registration and no database.
          GMSG="Gate $GNAME must pass. Its command, run from this folder, is: $GCMD
It currently fails with:
$TAIL$LINTLINE

Files in this folder right now:
$FILES
$PREV$REPLY_LINE
This folder is an Expo app (the official default template, already copied in). Read data/task.json for the goal. Make only this gate pass: edit the files it needs, run the command yourself, and fix errors until it exits 0. Do not break gates that already pass. Keep it a simple hello-world: no login, no registration, no database, no backend. Keep the expo version already in package.json; do not upgrade expo. Use npx expo install <name> for Expo packages and npm install <name> for the rest, so the versions exist; after installing, run npx expo install --fix. Never pin react or react-native by hand. package.json must be valid JSON. For the jest gate, tests live in __tests__ or *.test.js files and run with npx jest. Nobody can answer questions: do not ask, act and run the commands. Do not write a summary; stop when the command exits 0." ;;
        esac
        if [ "$OFFTRACK" = 1 ]; then
          HINT=""
          if [ -f "$ROOT/scripts/gate_hint.py" ]; then HINT="$(python3 "$ROOT/scripts/gate_hint.py" "$RUN_DIR" "$GNAME" 2>/dev/null || true)"; fi
          GMSG="RESET: your last try went off track (it talked about credentials, tokens or questions). Discard that attempt. Do not mention tokens, secrets, other projects or questions. Your only task is this gate's command. Write the files, run the command, stop only when it exits 0.
$HINT

$GMSG"
        fi
        OFFTRACK=0
        BEFORE="$(gate_snapshot)"
        echo "  [$GNAME] try $try"
        case "$GNAME" in G1_install_server|G7_*|G8_*)
          GMSG="$GMSG

RULES: nobody can answer questions, so never ask the user anything; act and run commands. If a tool call fails (for example the shell call with a missing command argument), call that tool again with every required argument filled in; never stop to describe the error or ask for the argument. Do not run npm ci or npm install unless the output names a missing module; run only the gate command otherwise. Keep exactly one test file in server/test (the one you write for this gate) and delete any other *.test.js there. Never delete or empty tsconfig.json. server/index.js must contain real code (check with wc -c server/index.js).
RECIPE (follow it exactly, writing every file with the Write tool):
$(cat "$ROOT/skills/foreman-express-server/SKILL.md")" ;;
        esac
        run_try "$GMSG" "$RUN_DIR/gate-$GNAME-try$try.log"  # run_try puts the brain first
        AFTER="$(gate_snapshot)"
        if [ "$WATCH_KILLED" = 1 ]; then OFFTRACK=1; echo "  [$GNAME] watchdog stopped try $try: off-track for ${OFFTRACK_SECS}s"; fi
        if grep -qiE "$OFFTRACK_PAT" "$RUN_DIR/gate-$GNAME-try$try.log"; then
          OFFTRACK=1
          echo "  [$GNAME] off-track reply (a failed try; reset next)"
        fi
        if run_gate "$GCMD"; then echo "  [$GNAME] PASS"; ev gate info "$GNAME passed on try $try"; GATE_OK=1; break; fi
        echo "  [$GNAME] still failing"
        # Every failed try uses up one of the 3 counted tries, off-track or not. An off-track try used to be free,
        # so a gate could loop on questions without ever reaching the limit (runs F, G7 and G8, 2026-11-27).
        COUNTED=$((COUNTED+1))
        if [ "$OFFTRACK" = 1 ]; then
          OFF_STRIKES=$((OFF_STRIKES+1))  # counted like any failed try; the gate ends only when the counted tries run out
        elif [ "$AFTER" = "$BEFORE" ]; then
          echo "  [$GNAME] no files changed"
        fi
        if [ "$COUNTED" = "$GATE_TRIES" ] && [ "${HARNESS_FALLBACK:-$TASK_FALLBACK}" = 1 ]; then  # HARNESS_FALLBACK=0 turns the scaffolding off to measure the model alone. The agent could not do it in 3 tries: harness scaffolding for the server gates only
          case "$GNAME" in G7_*|G8_*)
            python3 "$ROOT/scripts/server_fallback.py" "$RUN_DIR" "$GNAME" > /dev/null 2>&1 || true
            if run_gate "$GCMD"; then echo "  [$GNAME] PASS (harness fallback scaffolding)"; else echo "  [$GNAME] still failing after fallback"; fi ;;
          esac
        fi
      done
      if [ "$GATE_OK" != 1 ]; then gate_issue "$GNAME" "no pass after $COUNTED counted tries" "$RUN_DIR/gate-$GNAME-try$COUNTED.log"; fi
    done < "$GATE_LIST"
    if python3 "$ROOT/scripts/jury.py" --workdir "$RUN_DIR" --model "$FM_MODEL"; then
      echo "RUN PASS after round $round: $RUN_DIR"
      ev run done "RUN PASS after round $round"
      # The wizard's vision option: the vision model reads the saved screenshots against the spec (audit, not a gate).
      python3 "$ROOT/scripts/vision_audit.py" "$RUN_DIR" || ev run warn "vision audit failed; see vision-review.md"
      exit 0
    fi
  done
  echo "RUN FAIL after 2 rounds: $RUN_DIR"
  ev run error "RUN FAIL after 2 rounds; open bugs in runs/bug-tracker.jsonl"
  exit 1
else
  if [ "$HAVE_LOCK" = 1 ]; then
    if ! python3 "$GPU_LOCK_TOOL" acquire --pid "$$" --task "$TASK" --holder ForeManLocal-TUI >/dev/null; then
      echo "GPU lock not acquired (another run may hold it); stopping" >&2
      exit 3
    fi
    HOLD_PID="$$"
  fi
  # The TUI has no --agent flag in this OpenCode version (v2.4.1); select foreman-local in the UI.
  opencode
fi
