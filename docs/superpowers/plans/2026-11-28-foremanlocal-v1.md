# ForemanLocal v1: plan and status (2026-11-28)

## Built and tested
- Wizard: each feature question appears only after its feature is picked. Provider questions appear only after their feature is picked, and each lists only options with code behind it.
- Nine add-ons in templates/addons/: dark_mode, about_page, contact_links, image_gallery, notifications, calendar, background_tasks, sqlite_search, sqlite_backup. Each has source, a Jest test, an addon.json (packages, wiring line).
- Common placeholders (scripts/addon_placeholders.py): APP_NAME, APP_DESCRIPTION, CONTACT_DETAILS, REMINDER_HOUR, DATA, FEATURE_CHOICES. Written to src/addons/config.ts. Wizard answers are fixed; description values are filled only from what the person said.
- Model injection: addons.py adds the placeholder list and each chosen add-on's wiring step to the prompt that the planner and coder receive.
- scripts/apply_addons.py copies the chosen add-ons into a run folder, writes config.ts, installs packages in a clean npm environment, and records data/addons-applied.json. run.sh calls it after the app name is applied.
- Checks: 243 Python tests pass. In a scratch copy of the daddy-do run: Jest 19 of 19 pass; tsc reports no errors in add-on files (4 pre-existing errors remain in the starter's src/db/database.ts and src/components/animated-icon.web.tsx).

## Open, in order
1. Top 20 features per provider (starters, add-on kits, UI packs). Waiting on the Sonnet research report. Each entry needs a source URL and maintenance check before it becomes a wizard option. Provider selection: one or all, with conflict rules between options.
2. Edit map: which files the model edits for each wizard answer (to be written from the wiring steps and the template layout).
3. Rebuild daddy-do with the add-ons applied, then run the four gates (G1 install, G3 web bundle, G6 tests, G9 browser smoke).
4. Wizard fields with no consumer (checked in code 2026-11-28):
   - search_fallback_starter (f-search-fallback): now wired. scripts/search_fallback.py adds a brief for rnr-starter and obytes (the other starter is named, the license notice and data/steps.md record are required). run.sh adds it to ADDON_BRIEF. The agent must still fetch the other starter itself; the repo names are unverified.
   - overnight_autonomy: wired in run.sh (off turns the question-kill pattern off).
   - architect_model, coder_model, context_size: removed from the wizard (page, app.js, serve_web.py). Per-run opencode config is not honored: inline OPENCODE_CONFIG_CONTENT, OPENCODE_CONFIG file, and the model key all failed to change the model in opencode v2.4.1 (tested 2026-11-28).
   - self_document, target_branch, boilerplate, boilerplate_providers, context_files: read in serve_web.py (context_files also in spec_brief.py). Status: wired.
5. Starter template typing: tsc errors in database.ts and animated-icon.web.tsx pre-date this work.
6. Tests stay plain JavaScript; the template's tsconfig has no Jest types.

## Not in v1
- drizzle_orm (no build; expo-sqlite used directly).
- Options dropped for having no code: FTS5 search, expo-calendar permission write, dark-mode settings toggle, open-on-launch background check, photo library gallery.
