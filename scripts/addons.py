#!/usr/bin/env python3
"""Optional features the wizard can add to the hello-world app. Each one must work with no login and no backend. Features that store data keep it in a SQLite file on the device.

  addons.py --brief <task.json>   print the sentence the planner reads (empty when no add-on is chosen)
"""
import json
import sys

ADDON_KEYS = ("dark_mode", "about_page", "contact_links", "image_gallery",
              "notifications", "calendar", "background_tasks",
              "sqlite_search", "sqlite_backup", "drizzle_orm")
SHORT = {"dark_mode": "dark", "about_page": "about", "contact_links": "contact", "image_gallery": "gallery",
         "notifications": "notify", "calendar": "cal", "background_tasks": "bg",
         "sqlite_search": "search", "sqlite_backup": "backup", "drizzle_orm": "drizzle"}
BRIEF = {
    "dark_mode": "Dark mode: the app follows the phone's light or dark setting.",
    "about_page": "About page: a second screen that shows the business name and a short description.",
    "contact_links": "Contact links: tappable links for phone, map and website. Use only details given in the task; do not invent a phone number or address.",
    "image_gallery": "Image gallery: a screen with a grid of images in the assets folder, marked as placeholders.",
    "notifications": "Local notifications: a scheduled reminder with expo-notifications, set on the device with no server. Native iOS and Android only; guard these calls so the web build still runs.",
    "calendar": "Calendar: read and write events in the phone's own calendar with expo-calendar, asking for permission first. Native iOS and Android only; guard these calls so the web build still runs.",
    "background_tasks": "Background tasks: a daily background check with expo-task-manager and expo-background-task that reschedules recurring reminders. Native only; these do not run on web and need a development build, not Expo Go on Android.",
    "sqlite_search": "Full-text search: search the to-do records through an SQLite FTS5 table in expo-sqlite. Works on native; the prebuilt web build has no FTS, so guard it on web.",
    "sqlite_backup": "Backup and restore: save the on-device SQLite database to a file with expo-sqlite and share it with expo-sharing, and restore from a file picked with expo-document-picker.",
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


def addon_brief(chosen) -> str:
    keys = normalize_addons(chosen)
    if not keys:
        return ""
    return "Add these features to the app, all with no login and no backend. Data stays on the device: " + " ".join(BRIEF[k] for k in keys)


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
