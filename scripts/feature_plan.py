#!/usr/bin/env python3
"""Ask gemini-relay to plan the logic behind the wizard's features.

  feature_plan.py <task.json>   reads feature_logic and addons from the task and writes feature-plan.md
                                beside it. Does nothing when the user wrote no feature logic.

The build agent reads feature-plan.md when it exists, then checks the package docs before writing its own logic.
"""
import json
import pathlib
import subprocess
import sys

ASK = pathlib.Path.home() / "bin" / "ask-gemini"
FALLBACK = "gemini-relay did not answer. The build agent works out each feature from its package docs and writes the logic itself.\n"


def build_prompt(feature_logic: str, addons) -> str:
    features = ", ".join(addons) if addons else "none"
    return (
        "You plan how features of an Expo SDK 55 app work. The app has no server, and its data stays on the device. "
        "It must pass npm ci, npx expo export --platform web, and npx jest. "
        f"Chosen features: {features}. "
        f"The user describes what the app should do: {feature_logic} "
        "For each feature, list (1) the inputs it needs, (2) the package docs to check first, and "
        "(3) the logic to write yourself where the docs do not cover it. Keep it under 400 words."
    )


def write_plan(task_path: pathlib.Path) -> pathlib.Path | None:
    task = json.loads(task_path.read_text(encoding="utf-8"))
    text = (task.get("feature_logic") or "").strip()
    if not text:
        return None
    out = task_path.parent / "feature-plan.md"
    try:
        p = subprocess.run(
            [str(ASK), "--json", "--timeout", "150", build_prompt(text, task.get("addons") or [])],
            capture_output=True, text=True, timeout=400,
        )
        reply = (json.loads(p.stdout).get("reply") or "") if p.returncode == 0 else ""
    except (OSError, ValueError, subprocess.TimeoutExpired):
        reply = ""
    out.write_text(reply.strip() + "\n" if reply.strip() else FALLBACK, encoding="utf-8")
    return out


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    write_plan(pathlib.Path(args[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
