"""Search fallback: when the chosen starter lacks a component or form, look in the other starter.

Only the two UI starters have a pair: rnr-starter and obytes. The brief is added to the planner and
build prompts (run.sh ADDON_BRIEF) when the wizard option search_fallback_starter is on.
Repo names come from the provider research prompts and are not verified URLs; the agent must confirm them.
"""
import json
import sys

PAIRS = {
    "rnr-starter": ("obytes", "Obytes (create-obytes-app)"),
    "obytes": ("rnr-starter", "rnr-starter (uginy/rnr-starter)"),
}


def brief(task: dict) -> str:
    """Return the sentence for the prompt, or "" when the option is off or the starter has no pair."""
    if not task.get("search_fallback_starter"):
        return ""
    starter = str(task.get("boilerplate") or "")
    if starter not in PAIRS:
        return ""
    _other_key, other_label = PAIRS[starter]
    return (
        f"Search fallback: if a component or form this app needs is missing from the chosen starter, "
        f"look for it in {other_label} before writing it from scratch. Copy only what the app needs, "
        f"keep the source's license notice, and record in data/steps.md which file came from which starter."
    )


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != "--brief":
        print("usage: search_fallback.py --brief <task.json>", file=sys.stderr)
        sys.exit(2)
    with open(args[1], encoding="utf-8") as fh:
        print(brief(json.load(fh)))
