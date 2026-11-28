#!/usr/bin/env python3
"""The common placeholders every add-on reads from src/addons/config.ts.

A placeholder is a value the wizard answers (fill "wizard": the model must not change it) or a value the
model fills from the person's description (fill "description": use only what the person said, else the
default). config_ts() writes the file; brief_text() is the sentence the planner and coder read.
No double quotes in the wording, so the brief can sit inside the plan message.
"""
import json

PLACEHOLDERS = [
    ("APP_NAME", "wizard", "The app name the person entered. Shown in the app screens that display the name."),
    ("APP_DESCRIPTION", "wizard", "What the app does, from the feature description."),
    ("CONTACT_DETAILS", "description", "Phone, address and website exactly as the person gave them. Blank means no link is shown."),
    ("REMINDER_HOUR", "description", "Hour of day from 0 to 23 for a reminder with no time of its own. Use 9 unless the description names an hour."),
    ("DATA", "description", "The to-do data: table name, title column and the prefix for backup file names. Set them to the real names in the database code."),
    ("FEATURE_CHOICES", "wizard", "The provider answer for each feature. Read these; do not change them."),
]

# Wizard answer key (wizard_flow.FEATURE_CHOICE_IDS) -> FEATURE_CHOICES key.
ANSWER_TO_CONFIG = {
    "notify_provider": "notify",
    "calendar_provider": "calendar",
    "background_provider": "background",
    "search_provider": "search",
    "backup_provider": "backup",
    "dark_provider": "dark",
    "contact_provider": "contact",
    "about_provider": "about",
    "gallery_provider": "gallery",
}
DEFAULTS = {
    "notify": "expo_notifications",
    "calendar": "calendar_link",
    "background": "task_manager",
    "search": "sqlite_like",
    "backup": "sharing_picker",
    "dark": "system",
    "contact": "phone_map_web",
    "about": "name_description_links",
    "gallery": "placeholders",
}
DATA_DEFAULT = {"table": "todos", "titleColumn": "title", "backupPrefix": "todos"}
REMINDER_HOUR_DEFAULT = 9


def choices_from(task: dict) -> dict:
    given = task.get("feature_choices") or {}
    out = {}
    for answer, cfg in ANSWER_TO_CONFIG.items():
        out[cfg] = str(given.get(answer) or DEFAULTS[cfg])
    return out


def config_ts(task: dict) -> str:
    choices = choices_from(task)
    name = str(task.get("app_name") or task.get("task") or "App")
    desc = " ".join(str(task.get("feature_logic") or task.get("goal") or "").split())
    rows = "\n".join(f"  {k}: {json.dumps(v)}," for k, v in choices.items())
    data = ", ".join(f"{k}: {json.dumps(v)}" for k, v in DATA_DEFAULT.items())
    return (
        "// Written by scripts/apply_addons.py. The add-on code reads these placeholders.\n"
        "// Fill the description placeholders from what the person said; never invent a value.\n"
        f"export const APP_NAME = {json.dumps(name)};\n"
        f"export const APP_DESCRIPTION = {json.dumps(desc)};\n"
        'export const CONTACT_DETAILS = { phone: "", address: "", website: "" };\n'
        f"export const REMINDER_HOUR = {REMINDER_HOUR_DEFAULT};\n"
        f"export const DATA = {{ {data} }};\n"
        "export const FEATURE_CHOICES = {\n" + rows + "\n} as const;\n"
    )


def brief_text() -> str:
    parts = ["Placeholders in src/addons/config.ts, which every add-on reads:"]
    for name, how, what in PLACEHOLDERS:
        parts.append(f"{name} ({how}): {what}")
    return " ".join(parts)


if __name__ == "__main__":
    print(brief_text())
