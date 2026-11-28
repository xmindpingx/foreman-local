# Model brain: fixes, causes and what to avoid

## Check before any decision (read first; every plan, edit and gate try gets this)

Standing rules. Each one came from a run that broke:
- Expo Router apps: package.json "main" is "expo-router/entry". Never "node_modules/expo/AppEntry.js" (React #418, notes 3 and 4).
- Web output is "single" in app.json. Static output still crashed with #418.
- expo-sqlite on web needs "wasm" in metro.config.js assetExts, or the export fails.
- A run is PASS only when every gate in task.json passes, and the browser gate G9_browser_smoke must be one of them. G1, G3 and G6 alone passed a crashing app (note 4).
- Plan the chosen add-ons and feature logic by name. Features live in src/app and src/components, not App.js. A plan that is only the template steps is rejected.
- A chosen add-on or feature with no code and no test is not done. Template-only output is not a pass.
- Gate keys starting G7_ go to the server recipe in run.sh. The browser gate is G9_browser_smoke.
- Run "npm install" before any "npm ci" when there is no package-lock.json yet.
- Stop a process by explicit PID. pkill -f on a pattern that appears in the shell's own command line killed the shell and the wizard server (2026-11-28).
- Ports 8092, 8095 and 8097 may be taken by other projects. Check with ss -ltnp before binding.

This is the only fix record. scripts/run.sh appends it to the prompt for every gate try when the task's decision_log option is on. Raw evidence stays in data/mistakes.jsonl (gitignored; "row N" below means line N there). Open gate issues go to runs/bug-tracker.jsonl.

## Fixed and in place
- npm EALLOWSCRIPTS on project installs (row 32, 2026-11-26). Fix: run.sh and jury.py unset the npm_* variables and set NPM_CONFIG_USERCONFIG=/dev/null. Avoid: allow-scripts in npm config for project installs.
- "Nothing to compact yet" in OpenCode (rows 5 to 25). Confirmed cause: the global compaction setting (auto on, keep 12000, buffer 15%). Paired runs: unchanged config failed 2 of 2; compaction.auto=false passed 2 of 2. The generated project config sets disable_auto_compaction. Avoid: bisecting MCP servers, plugins or providers again; rows 14, 23 and 24 ruled them out.
- Gate stopped after two tries on off-track replies (2026-11-27). Fix: the early exit was removed; a gate ends only when gate_tries (task field, default 3) are used up. A gate with no pass is logged to runs/bug-tracker.jsonl. Avoid: exits that skip counted tries. A question is a failed try.
- Agent name: use foreman-local, the agent defined in .opencode/agents (row 1). Runs since use it.

## Confirmed causes: do not repeat
- The build agent printed a tool call as JSON text and built nothing (row 12, FM_coder). Avoid: FM_coder as the build agent. BUILD_AGENT defaults to foreman-local.
- Model answered without reading data/task.json (row 3). Read data/task.json and data/plan.md before any edit.
- ollama /api/show returns 500 for llama3.2-vision and llama-guard3 (row 20). FM_ models are fine. Avoid the broken ones.
- python is not installed here; use python3. Test files match test_*.py (rows 26 and 27).
- The server has no dependencies (2026-11-27): server/package.json declares none and there is no lock file, so the module fails and npm ci cannot run. Avoid: hand-editing server/ to pass a gate. Declare express and create the lock file by running npm.
- Harness fallback writes minimal server files after the last try on G7 or G8. Those files are scaffolding, not model output. Avoid: counting them as the model's work. The wizard option harness_fallback is off by default.

## Open or unverified (from 2026-11-26 todo-smoke, rows 29 to 31)
- Verdicts attributed to the wrong agent (row 30). Check the jury attribution line in each run.
- The agent writes into the repo root, so stray files land there (row 31). Check the run folder.
- Jury reads the checks key, and a task without checks fails (row 4). Confirm checks exist before a run.

## Standing rules
- Never ask the user a question. Act, run the gate command, and report the result.
- Never claim a gate passed without running its command.
- Never mention tokens, secrets, credentials or other projects.

## Hello-world run, 2026-11-27 (Expo default template): causes and fixes
Read this before any gate try. These came from the run in runs/hello-world-20261127-211751.

- G6 jest fails with a Babel SyntaxError in __tests__/App.test.js. Cause: package.json has no jest preset and no jest-expo. Fix: run `npx expo install jest-expo jest`, then set "jest": {"preset": "jest-expo"} in package.json, then run `npx jest`. Avoid: writing a babel config or .babelrc (expo supplies it), and running jest with no preset.
- G3 web bundle fails with "Minified React error #527" (react-dom 19.2.0 does not match the react version Expo installed). Cause: package.json has no react or react-native entries, and react-dom is hand-pinned to 19.2.0. Fix: remove the hand-pinned react-dom line, run `npx expo install --fix`, then `npx expo install react react-dom react-native react-native-web`, then `npm install`, then `npx expo export --platform web`. Avoid: pinning react, react-dom or react-native by hand, and wiping node_modules in a loop.
- Off-track replies ("Would you like me to proceed?", "Shall I try...?") are counted as failed tries. Fix: no question ever; pick the first option and run the gate command. Avoid: ending a reply with a question.
- Metro reads any package.json above the run folder. A broken runs/package.json broke every gate in this run and was moved aside. Avoid: writing package.json or any file outside the run folder.
- The Expo version to keep is the one in the template's package.json (expo ^55.0.32). Avoid: `npm view expo version` or any newer Expo major.
- G6 jest, second failure (2026-11-27): a jest.config file names a ts-jest transform, but ts-jest is not installed, so jest stops with "Module <rootDir>/node_modules/ts-jest in the transform option was not found". Fix: delete any jest.config.* file, install jest-expo with `npx expo install jest-expo jest`, put "jest": {"preset": "jest-expo"} in package.json, then run `npx jest`. Avoid: ts-jest, and any transform not installed. A test file with no tests must still pass with exit 0, so add one real test under __tests__ if none exists.
- G3 React fix confirmed working: after react, react-dom and react-native are set by `npx expo install`, `npx expo export --platform web` exits 0.
- G6 jest, third failure (2026-11-27): __tests__/App.test.js is ONE line with literal backslash-n text instead of newlines, so Babel stops at "Expecting Unicode escape sequence" (1:27). Fix: rewrite the file with the write tool so every statement is on its own real line. Avoid: writing files with \n escapes or inside one echo/heredoc. Then run `npx jest`.
- The test imports @testing-library/react-native, which is not installed. Fix: `npm install --save-dev @testing-library/react-native react-test-renderer`, then `npx jest`. Avoid: importing any package that is not in package.json.
- The first jest preset line is now in package.json (preset jest-expo). Keep it. Do not add a jest.config file.
- G6 jest, fourth failure (2026-11-27): `npm install --save-dev react-test-renderer` fails with ERESOLVE. react-test-renderer 19.3.1 needs react ^19.3.1, but the project has react 19.2.0. Fix: install react-test-renderer at the same version as react (`npm install --save-dev react-test-renderer@19.2.0`, or read react's version from package.json), or use `npx expo install` so the versions match. Avoid: --force and --legacy-peer-deps, and any react-test-renderer newer than react.
- G6 jest, fifth failure (2026-11-27): __tests__/App.test.js uses <App /> but has no import for App, so jest reports "ReferenceError: App is not defined". Fix: add `import App from '../App';` (App.js is at the run folder root). Avoid: rewriting the test without its import lines.
- A TypeScript error in src/components/animated-icon.web.tsx (missing ./animated-icon.module.css) is not a jest failure. Do not touch it to make jest pass; leave it.

## G3 web export, resolved 2026-11-28 (el-otro-lado-base run): what fixed it
- G3 "Unable to resolve module @/..." (server-render bundle, render.js) : tsconfig maps `@/*` to `./src/*`, and the server-render bundle cannot resolve that alias. Fix: rewrite every `@/x` import to a relative path under src (scratch script /tmp/rel_alias.py, not in the repo; the same rewrite can be done by hand). Avoid: keeping `@/` imports for the web export.
- G3 "Unable to resolve module ../assets/..." : with the `@/*` -> `./src/*` mapping, assets must sit under src. Fix: copy the root `assets/` folder to `src/assets/`. Avoid: leaving assets only at the project root while the code imports `@/assets/...`.
- G3 "Unable to resolve module expo-device / expo-image / expo-symbols / expo-web-browser / react-native-reanimated / react-native-worklets / @react-navigation/native": imported but not in package.json. Fix: `npx expo install <pkg>` for the Expo packages and `npm install @react-navigation/native`, run with the clean npm environment from run.sh. Avoid: hand-written versions.
- G3 "Minified React error #527" (react 19.3.1 vs react-dom 19.2.0): fix `npx expo install react react-dom`, which sets both to 19.2.0. Avoid: `react: ^19.3.1` next to a hand-pinned react-dom.
- Result: `npx expo export --platform web` exits 0 (Exported: dist) and the gate passes; G1, G3 and G6 all PASS, RUN PASS.

## Watchdog check (2026-11-27)
- Checked the stop pattern against the real gate logs. Tail hits: G3 try1 "Could you please provide", G3 try2 "Would you like to proceed", G6 try1 "Would you like to proceed", G6 try2 "Would you like me to proceed". All four are real questions from the model, so the watchdog stopped correct tries.
- The earlier hypothesis that the watchdog misfires on normal output is not supported. The fix is on the model side: no question ever.

## G6 "No tests found" (run el-otro-lado-base-20261127-233928, 2026-11-28)
- Symptom: `npx jest` prints "No tests found, exiting with code 1", with 0 test matches. The app has no test file, and the model made no file changes on tries 1 and 3.
- Fix: create `__tests__/App.test.js` with a render test: `import App from "../App";`, render it with `render` from @testing-library/react-native, and expect the tree to be non-null. Use the jest-expo preset already in package.json. Install `@testing-library/react-native` and `react-test-renderer@19.2.0` (the same version as react 19.2.0). Use `npm install --save-dev` for these, not a hand-written version. Then run `npx jest`.
- Avoid: writing the test as one line with literal backslash-n text (see the fifth failure above), importing a path that does not exist, and creating a jest.config file.

## G6 after manual fixes, hello-world-base run (2026-11-28)
- Symptom: G6 tries 1 to 3 made no pass. The model asked questions (off-track) and left `__tests__/App.test.js` as one line with literal backslash-n text. `package.json` had no jest preset.
- Fix that passed: write the test with real line breaks, set `"jest": {"preset": "jest-expo"}` in package.json, then run `npx expo install jest-expo jest` (it was not in node_modules), then `npx jest` exits 0.
- Avoid: a jest preset with jest-expo missing from node_modules (Jest then fails with "Preset jest-expo not found"), and running npm commands with npm_* variables still set (unset them first, as run.sh does).

## Base hello-world, overnight 2026-11-28: causes and fixes (verified by the run log)
- G6 "Expecting Unicode escape sequence" with __tests__/App.test.js written as one line with literal backslash-n text. Cause: the model writes the file that way on tries 1 to 3. Fix in harness: scripts/norm_server.py now also unescapes one-line .js files in the run folder's __tests__ (commit 77c4300, tests/test_norm_server.py). Avoid: relying on the model to write real newlines.
- G3 "Minified React error #527 (19.3.1 vs 19.2.0)" even after package.json says react 19.2.0. Cause: node_modules still had react 19.3.1, because the install step failed on EALLOWSCRIPTS. Fix that passed: clear every npm_* variable, set NPM_CONFIG_USERCONFIG=/dev/null, then `npx expo install react@19.2.0 react-dom@19.2.0`, then `npx expo export --platform web` exits 0. Avoid: editing package.json alone and not reinstalling, and running npm with npm_* variables still set.
- Result: G1, G3 and G6 all PASS, RUN PASS after round 1 for runs/hello-world-base-20261128-032240.
- Harness guard (2026-11-28): before every gate, run.sh runs scripts/react_check.py. If react and react-dom differ, or node_modules does not match the react-dom in package.json, the harness runs `npx expo install react@<v> react-dom@<v>` with the npm_* variables cleared (log in react-fix.log). You do not need to fix this by hand. Avoid: editing package.json to a new React version without reinstalling.

## Self-fix note: Dads Reminders passed every gate but crashed in the browser (2026-11-28)

Run: runs/dads-reminders-dark-notify-cal-bg-search-20261128-081729

**What happened.** The run passed G1 (npm ci), G3 (expo export --platform web) and G6 (jest) on round 1. Opened in a browser, the page was blank. The console showed React minified error #418 (server HTML does not match client render), thrown from AppEntry.

**Cause.**
- src/app/_layout.tsx read useColorScheme from react-native directly, not the hydration-safe hook in src/hooks/use-color-scheme.web.ts. On web the server render and the first client render disagreed, so hydration failed.
- The template screens (Welcome to Expo, explore tab, animated splash) were still in place. The app did not match the requested features.

**Why the gates missed it.** The gates never load the page. Export proves the bundle builds, not that it runs. jest tested pure logic and App.js (a placeholder), not the routes. Nothing checked the browser console.

**Fix.**
- Layout rewritten to standard expo-router Tabs, theme from the hydration-safe hook.
- Template explore route and app-tabs components removed.
- Home shows open high-priority to-dos. To-do screen adds priority, cycles it, and searches with a SQLite LIKE query that escapes wildcards.
- Tests updated for priority, search and the high-priority filter.

**Gate to add (G7_browser_smoke).** Serve the exported dist, open each route in headless Chromium, and fail on any uncaught exception or console error, or if #root is empty. Evidence: this run's failure would have been caught by G7 and sent back to the build loop.

**Still not built.** Notifications, calendar and background tasks (the add-ons) have no implementation in this pass. They need native testing, which the gates do not cover.

## Self-fix note 2: #418 hydration crash fixed by single-page output (2026-11-28)

Run: runs/dads-reminders-dark-notify-cal-bg-search-20261128-081729

**Bisect.** The crash happened on every route, even with a bare Slot layout and plain text, and the hello-world base build also crashed. Removing expo-sqlite did not change it. Versions checked: react and react-dom 19.2.0, react-native-web 0.21.4, expo-router 55.0.18, one copy of React.

**Fix.** app.json web output changed from "static" to "single". The static export pre-rendered HTML on the server, and the browser hydrated it into a different tree (React #418). Single-page output has no server HTML to mismatch. With it, the gate passes on all routes.

**Gate.** scripts/gate_browser_smoke.py (G7) loads each route in headless Chromium and fails on uncaught exceptions, console errors, or an empty #root. It caught the crash before the fix. Routes load index.html when a single-page export has no per-route file. It is not yet in run.sh.

**Open.** expo-sqlite's web worker cannot resolve wa-sqlite.wasm under the dev server. The static and single exports still build. SQLite on web needs a metro config (wasm asset extension) before the web build can use the database. The native build is untested.

## Self-fix note 3: real root cause of #418 is the app entry point (2026-11-28)

Correction to note 2. Single-page output hid the problem; it did not fix it.

**Cause.** package.json "main" was node_modules/expo/AppEntry.js. That entry loads the root App.js placeholder ("App"), not expo-router. The static server pre-rendered the real routes (Focus, tabs), so the server HTML and the browser's placeholder disagreed. That is React #418.

**Fix.**
- package.json "main" set to expo-router/entry.
- metro.config.js added: assetExts includes wasm, which expo-sqlite web needs for wa-sqlite.wasm. Without it the export fails.
- app.json web output stays "single". Static output still failed with #418 after the entry fix, so single output is used until static is re-tested.

**Verified.** Export exits 0. G7 gate passes on /, /todo and /settings. Headless check shows "Focus", the Home/To-do/Settings tabs, and 0 console errors. Jest passes 14 tests.

**Harness rule.** An Expo router app must have "main": "expo-router/entry". The gate fails on a placeholder entry, but only when the placeholder renders different HTML than the server.


## Self-fix note 4: the brain never reached the daddy-do build, and G7 was not wired (2026-11-28)

**What happened.** The daddy-do run printed "RUN PASS". G1, G3 and G6 passed, but the web app still crashed with React #418, the bug in note 3. Two gaps caused it. First, run.sh gave the brain only to failing-gate fix prompts. G3 and G6 passed, so no fix prompt ran, and the architect's plan prompt never had the brain. Second, the browser smoke gate was never in the run's checks, so nothing loaded the page.

**Fix.**
- The expo-sqlite template now ships the note 3 fix: "main" is expo-router/entry, web output is "single", and metro.config.js adds wasm.
- The browser smoke gate is wired as G9_browser_smoke, not G7. run.sh routes every G7_* key to the server recipe. G9 runs after G3 and serves its dist. serve_web.checks_for adds G3 when G9 is chosen.
- run.sh adds the brain to the plan prompt when decision_log is on.

**Harness rule.** A run is not PASS on G1, G3 and G6 alone. The browser smoke gate must also pass.

**Correction to note 3.** Its line "The gate fails on a placeholder entry" was wrong when written: no browser gate ran. G9_browser_smoke is the check that catches it.
