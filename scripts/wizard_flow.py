#!/usr/bin/env python3
"""The wizard's question flow: where the app runs, and what its server would have to do.

  wizard_flow.py --brief <task.json>   the sentence the planner reads about where the app runs (empty when the task has no runtime)
"""
import json
import sys

RUNTIMES = ("device", "server")
DEVICE_SCORES = ("none", "platform")
SERVER_NEEDS = ("accounts", "top_scores", "synced_progress", "live_shared", "purchase_check")
TIERS = ("simple", "complex")
PLAIN = {
    "accounts": "logins",
    "top_scores": "top scores",
    "synced_progress": "progress saved across devices",
    "live_shared": "live data shared by many players at once",
    "purchase_check": "checking purchases",
}

# Provider pairs that cannot be used together: ((group, option), (group, option)).
# Only pairs verified against an official source go here. Empty until that research is done.
PROVIDER_EXCLUDES = ()

FLOW = [
    {"id": "where", "ask": "Where does the app run?", "type": "choice",
     "options": [{"value": "device", "label": "Only on the buyer's device"},
                 {"value": "server", "label": "On a server too"}]},
    {"id": "scores", "ask": "Do players compare top scores?", "type": "choice",
     "show_if": {"id": "where", "equals": "device"},
     "options": [{"value": "none", "label": "No scores"},
                 {"value": "platform", "label": "Yes, through the phone's game service (Game Center or Google Play Games)"}]},
    {"id": "server_needs", "ask": "What does the server do? Pick every job it has.", "type": "multi",
     "show_if": {"id": "where", "equals": "server"},
     "options": [{"value": "accounts", "label": "Logins (accounts)"},
                 {"value": "top_scores", "label": "Top scores kept on our server"},
                 {"value": "synced_progress", "label": "Progress saved across devices"},
                 {"value": "live_shared", "label": "Live data shared by many players (events, tournaments, live stats)"},
                 {"value": "purchase_check", "label": "Checking purchases on our server"}]},
    {"id": "server_tier", "ask": "How big is the server job?", "type": "choice",
     "show_if": {"id": "server_needs", "any": ["synced_progress", "live_shared"]},
     "options": [{"value": "simple", "label": "Simple: logins, scores and saved progress in one small database"},
                 {"value": "complex", "label": "Complex: a managed database that keeps live data up to date for many players"}],
     "default": "simple", "default_when_any": {"live_shared": "complex"}},
    # Features. Each provider question shows only when its feature is picked (show_if on "addons").
    {"id": "addons", "ask": "Which features should the app have? Pick every one you want.", "type": "multi",
     "options": [{"value": "dark_mode", "label": "Dark mode"},
                 {"value": "about_page", "label": "About page"},
                 {"value": "contact_links", "label": "Contact links"},
                 {"value": "image_gallery", "label": "Image gallery"},
                 {"value": "notifications", "label": "Reminders (notifications)"},
                 {"value": "calendar", "label": "Calendar"},
                 {"value": "background_tasks", "label": "Background check"},
                 {"value": "sqlite_search", "label": "Search over to-dos"},
                 {"value": "sqlite_backup", "label": "Backup and restore"}]},
    {"id": "notify_provider", "ask": "How should reminders be sent?", "type": "choice", "default": "expo_notifications",
     "show_if": {"id": "addons", "any": ["notifications"]},
     "options": [{"value": "expo_notifications", "label": "On the phone with expo-notifications (no server)"},
                 {"value": "none", "label": "Do not send notifications"}]},
    {"id": "calendar_provider", "ask": "How should tasks reach the calendar?", "type": "choice", "default": "calendar_link",
     "show_if": {"id": "addons", "any": ["calendar"]},
     "options": [{"value": "calendar_link", "label": "Add-to-calendar link (opens the phone calendar; no permission needed)"}]},
    {"id": "background_provider", "ask": "How should the reminder check run?", "type": "choice", "default": "task_manager",
     "show_if": {"id": "addons", "any": ["background_tasks"]},
     "options": [{"value": "task_manager", "label": "About every 12 hours in the background (expo-task-manager and expo-background-task)"}]},
    {"id": "search_provider", "ask": "Which search should be used?", "type": "choice", "default": "sqlite_like",
     "show_if": {"id": "addons", "any": ["sqlite_search"]},
     "options": [{"value": "sqlite_like", "label": "SQLite LIKE search in expo-sqlite (works on native and web)"}]},
    {"id": "backup_provider", "ask": "How should backup and restore work?", "type": "choice", "default": "sharing_picker",
     "show_if": {"id": "addons", "any": ["sqlite_backup"]},
     "options": [{"value": "sharing_picker", "label": "Share a copy of the database, restore from a picked file (expo-sharing, expo-document-picker)"},
                 {"value": "file_only", "label": "Keep backups on the device only (no sharing)"}]},
    {"id": "dark_provider", "ask": "How should dark mode be chosen?", "type": "choice", "default": "system",
     "show_if": {"id": "addons", "any": ["dark_mode"]},
     "options": [{"value": "system", "label": "Follow the phone setting"}]},
    {"id": "contact_provider", "ask": "Which contact links should the app show?", "type": "choice", "default": "phone_map_web",
     "show_if": {"id": "addons", "any": ["contact_links"]},
     "options": [{"value": "phone_map_web", "label": "Phone, map and website (only the details you give)"},
                 {"value": "web_only", "label": "Website only"}]},
    {"id": "about_provider", "ask": "What should the about page show?", "type": "choice", "default": "name_description_links",
     "show_if": {"id": "addons", "any": ["about_page"]},
     "options": [{"value": "name_description", "label": "Name and description only"},
                 {"value": "name_description_links", "label": "Name, description and contact links"}]},
    {"id": "gallery_provider", "ask": "What should the gallery show?", "type": "choice", "default": "placeholders",
     "show_if": {"id": "addons", "any": ["image_gallery"]},
     "options": [{"value": "placeholders", "label": "Placeholder tiles (add real photos later)"}]},
]

# The answers the feature questions save into data/task.json under feature_choices.
FEATURE_CHOICE_IDS = ("notify_provider", "calendar_provider", "background_provider", "search_provider",
                      "backup_provider", "dark_provider", "contact_provider", "about_provider", "gallery_provider")


def feature_choices(body) -> dict:
    """The provider answers the person can see, keyed by question id. Hidden questions are left out."""
    out = {}
    for qid in FEATURE_CHOICE_IDS:
        if body.get(qid):
            out[qid] = str(body[qid])
    return out


def _question(qid: str) -> dict:
    return next(q for q in FLOW if q["id"] == qid)


def _shown(q: dict, answers: dict) -> bool:
    cond = q.get("show_if")
    if not cond:
        return True
    got = answers.get(cond["id"])
    if "equals" in cond:
        return got == cond["equals"]
    return any(v in (got or []) for v in cond["any"])


def visible_ids(answers) -> list:
    answers = answers or {}
    return [q["id"] for q in FLOW if _shown(q, answers)]


def presume_tier(needs) -> str:
    q = _question("server_tier")
    for need, tier in q["default_when_any"].items():
        if need in needs:
            return tier
    return q["default"]


def conflicts(a: tuple, b: tuple) -> bool:
    """True when two (group, option) pairs are listed as unusable together."""
    return any({a, b} == {x, y} for x, y in PROVIDER_EXCLUDES)


def compatible_options(groups: dict, group: str, chosen: dict) -> list:
    """Options for one provider group that do not conflict with any provider chosen in another group."""
    out = []
    for opt in groups[group]:
        if not any(g2 != group and conflicts((group, opt), (g2, o2)) for g2, o2 in chosen.items()):
            out.append(opt)
    return out


def check_providers(groups: dict, chosen: dict) -> None:
    """Raise ValueError when any two chosen providers conflict."""
    items = list(chosen.items())
    for i, (g1, o1) in enumerate(items):
        for g2, o2 in items[i + 1:]:
            if conflicts((g1, o1), (g2, o2)):
                raise ValueError(f"{o1} ({g1}) cannot be used with {o2} ({g2})")


def derive(body) -> dict:
    body = body or {}
    where = body.get("where") or "device"
    if where not in RUNTIMES:
        raise ValueError("where must be device or server")
    if where == "device":
        scores = body.get("scores") or "none"
        if scores not in DEVICE_SCORES:
            raise ValueError("device-only apps can use scores none or platform")
        return {"runtime": "device", "server_needs": [], "server_tier": "none", "scores": scores}
    needs = body.get("server_needs") or []
    if not isinstance(needs, list):
        raise ValueError("server_needs must be a list")
    unknown = [n for n in needs if n not in SERVER_NEEDS]
    if unknown:
        raise ValueError("unknown server jobs: " + ", ".join(str(u) for u in unknown))
    chosen = [n for n in SERVER_NEEDS if n in needs]
    if not chosen:
        raise ValueError("pick at least one server job, or choose device only")
    tier = body.get("server_tier") or presume_tier(chosen)
    if tier not in TIERS:
        raise ValueError("server_tier must be simple or complex")
    return {"runtime": "server", "server_needs": chosen, "server_tier": tier,
            "scores": "server" if "top_scores" in chosen else "none"}


def brief(task) -> str:
    task = task or {}
    runtime = task.get("runtime")
    if runtime == "device":
        if task.get("scores") == "platform":
            return ("The app runs only on the buyer's device, with no server. Top scores use the phone's game service, "
                    "so write no server code.")
        return "The app runs only on the buyer's device, with no server."
    if runtime == "server":
        # Every server tier uses the simple recipe for now: no complex recipe exists yet (user decision, 2026-11-27).
        jobs = ", ".join(PLAIN[n] for n in task.get("server_needs") or [])
        return "The app needs a server for: " + jobs + ". Build a simple server with express and sqlite that does these jobs."
    return ""


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "--brief":
        with open(args[1], encoding="utf-8") as f:
            print(brief(json.load(f)))
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
