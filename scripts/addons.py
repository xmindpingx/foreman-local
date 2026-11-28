#!/usr/bin/env python3
"""Optional features the wizard can add to the hello-world app. Each one must work with no login and no backend. Features that store data keep it in a SQLite file on the device.

  addons.py --brief <task.json>   print the sentence the planner reads (empty when no add-on is chosen)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import addon_placeholders  # noqa: E402

ADDON_KEYS = ("dark_mode", "about_page", "contact_links", "image_gallery",
              "notifications", "calendar", "background_tasks",
              "sqlite_search", "sqlite_backup", "drizzle_orm")
SHORT = {"dark_mode": "dark", "about_page": "about", "contact_links": "contact", "image_gallery": "gallery",
         "notifications": "notify", "calendar": "cal", "background_tasks": "bg",
         "sqlite_search": "search", "sqlite_backup": "backup", "drizzle_orm": "drizzle"}
BRIEF = {
    "dark_mode": "Dark mode: the app follows the phone's light or dark setting (src/addons/theme.ts).",
    "about_page": "About page: a screen at /about that shows the business name and description, with contact links when the person asked for them (src/app/about.tsx).",
    "contact_links": "Contact links: tappable phone, map and website links built only from the details the person gave (src/addons/contact.ts, src/app/contact.tsx). Fill CONTACT_DETAILS in src/addons/config.ts from the description; do not invent a phone number or address.",
    "image_gallery": "Image gallery: a screen at /gallery with a grid of placeholder tiles (src/app/gallery.tsx).",
    "notifications": "Local notifications: scheduled reminders with expo-notifications, on the device with no server (src/addons/notifications.ts). Call scheduleReminder for each reminder; the web build skips it.",
    "calendar": "Calendar: an add-to-calendar link that opens the phone calendar with the event filled in; no permission is asked (src/addons/calendar.ts).",
    "background_tasks": "Background checks: a background check about every 12 hours with expo-task-manager and expo-background-task (src/addons/background.ts). Call setCheckHandler with the reminder check and registerBackgroundCheck once at app start. Native only; needs a development build on Android.",
    "sqlite_search": "Search over to-dos: SQL LIKE search in expo-sqlite (src/addons/search.ts), with % and _ matched literally. Use the real table and column names of the to-do data.",
    "sqlite_backup": "Backup and restore: share a copy of the on-device SQLite database with expo-sharing and restore from a file picked with expo-document-picker (src/addons/backup.ts). The app supplies replaceDatabase to restoreBackup.",
    "drizzle_orm": "Typed database layer: drizzle-orm over expo-sqlite with a schema and versioned migrations run on app start. Versions for this setup are not verified yet.",
}


def normalize_addons(value) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("add-ons must be a list")
    unknown = [v for v in value if v not in ADDON_KEYS]
    if unknown:
        raise ValueError("unknown add-ons: " + ", ".join(str(u) for u in unknown))
    return [k for k in ADDON_KEYS if k in value]


def variation_name(chosen) -> str:
    keys = list(chosen or [])
    if not keys:
        return "base"
    if set(keys) == set(ADDON_KEYS):
        return "all"
    return "-".join(SHORT[k] for k in ADDON_KEYS if k in keys)


def wiring_for(key: str) -> str:
    """The one-line wiring step the model must do for this add-on (from templates/addons/<key>/addon.json)."""
    path = Path(__file__).resolve().parent.parent / "templates" / "addons" / key / "addon.json"
    if not path.is_file():
        return ""
    return json.loads(path.read_text(encoding="utf-8")).get("wiring", "")


def addon_brief(chosen) -> str:
    keys = normalize_addons(chosen)
    if not keys:
        return ""
    wires = [wiring_for(k) for k in keys]
    wiring = " Wire them in: " + " ".join(w for w in wires if w)
    return addon_placeholders.brief_text() + " " + "The add-on code for these features is already in the project (src/addons and src/app; settings in src/addons/config.ts). Customize it to the description the person gave; do not rewrite it from scratch. Add these features, all with no login and no backend. Data stays on the device: " + " ".join(BRIEF[k] for k in keys) + wiring


def feature_logic_brief(text, has_plan: bool) -> str:
    text = " ".join((text or "").split()).replace('"', "'")
    if not text:
        return ""
    plan = " A plan from gemini-relay is in data/feature-plan.md; read it first." if has_plan else ""
    return ("How the app should use these features, from the user: " + text.rstrip(".") + ". " +
            "For each feature, first decide what it needs as input, then check the package docs for how to handle it, and write the logic yourself where the docs do not cover it." + plan)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "--brief":
        task = json.loads(open(args[1], encoding="utf-8").read())
        import pathlib
        has_plan = (pathlib.Path(args[1]).parent / "feature-plan.md").exists()
        print(" ".join(x for x in (addon_brief(task.get("addons")), feature_logic_brief(task.get("feature_logic"), has_plan)) if x))
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
