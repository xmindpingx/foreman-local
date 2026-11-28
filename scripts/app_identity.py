#!/usr/bin/env python3
"""Turn the wizard's app name into a slug, and write name and slug into a generated app.

  app_identity.py <run folder> <task.json>   apply app_name from task.json (no-op when it is absent)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path


def slugify(name: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def identity(name) -> dict:
    text = str(name or "").strip()
    if not text:
        raise ValueError("app name is required")
    slug = slugify(text)
    if not slug:
        raise ValueError("app name needs at least one letter or digit")
    return {"app_name": text, "app_slug": slug}


def run_prefix(task: dict) -> str:
    """Run folders are named <app-slug>-<variation> when the wizard gave an app name, else <task>."""
    import addons
    slug = str(task.get("app_slug") or "")
    if not slug:
        return str(task.get("task") or "")
    return f"{slug}-{addons.variation_name(addons.normalize_addons(task.get('addons')))}"


def _update_json(path: Path, change) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def apply_identity(root: Path, app_name: str, slug: str) -> None:
    root = Path(root)
    app_json = root / "app.json"
    if app_json.is_file():
        def set_app(data):
            target = data["expo"] if isinstance(data.get("expo"), dict) else data
            target["name"] = app_name
            target["slug"] = slug
        _update_json(app_json, set_app)
    package_json = root / "package.json"
    if package_json.is_file():
        def set_pkg(data):
            data["name"] = slug
        _update_json(package_json, set_pkg)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "--prefix":
        print(run_prefix(json.loads(Path(args[1]).read_text(encoding="utf-8"))))
        return 0
    root, task_path = Path(args[0]), Path(args[1])
    task = json.loads(task_path.read_text(encoding="utf-8"))
    if not task.get("app_name"):
        return 0
    ident = identity(task["app_name"])
    apply_identity(root, ident["app_name"], ident["app_slug"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
