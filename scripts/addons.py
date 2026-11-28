#!/usr/bin/env python3
"""Optional features the wizard can add to the hello-world app. Each one must work with no login, no database and no backend.

  addons.py --brief <task.json>   print the sentence the planner reads (empty when no add-on is chosen)
"""
import json
import sys

ADDON_KEYS = ("dark_mode", "about_page", "contact_links", "image_gallery")
SHORT = {"dark_mode": "dark", "about_page": "about", "contact_links": "contact", "image_gallery": "gallery"}
BRIEF = {
    "dark_mode": "Dark mode: the app follows the phone's light or dark setting.",
    "about_page": "About page: a second screen that shows the business name and a short description.",
    "contact_links": "Contact links: tappable links for phone, map and website. Use only details given in the task; do not invent a phone number or address.",
    "image_gallery": "Image gallery: a screen with a grid of images in the assets folder, marked as placeholders.",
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
    return "Add these features to the app, all with no login, no database and no backend: " + " ".join(BRIEF[k] for k in keys)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "--brief":
        task = json.loads(open(args[1], encoding="utf-8").read())
        print(addon_brief(task.get("addons")))
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
