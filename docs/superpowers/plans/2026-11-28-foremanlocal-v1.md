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
4. Known gaps in the wizard, still unwired: architect and coder model choice, context size, overnight autonomy, self document, target branch, search fallback starter, boilerplate providers, context files. Decide for each: wire or hide.
5. Starter template typing: tsc errors in database.ts and animated-icon.web.tsx pre-date this work.
6. Tests stay plain JavaScript; the template's tsconfig has no Jest types.

## Not in v1
- drizzle_orm (no build; expo-sqlite used directly).
- Options dropped for having no code: FTS5 search, expo-calendar permission write, dark-mode settings toggle, open-on-launch background check, photo library gallery.
