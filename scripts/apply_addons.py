#!/usr/bin/env python3
"""Copy the wizard's chosen add-ons into a run folder and install the packages they need.

  apply_addons.py <run_dir> <task.json> [--skip-install]

For each chosen add-on, copies templates/addons/<key>/ (src/ and __tests__/; addon.json is not copied)
into the run folder. Writes src/addons/config.ts from the wizard's answers and the common placeholders
(addon_placeholders.py), installs the packages listed in each addon.json with `npx expo install`, and
records the result in data/addons-applied.json. drizzle_orm has no build and is listed as skipped;
notifications with answer "none" is skipped. Exits 1 when the package install fails.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import addon_placeholders  # noqa: E402

TEMPLATES = ROOT / "templates" / "addons"
NOT_BUILT = {"drizzle_orm"}


def config_ts(task: dict) -> str:
    return addon_placeholders.config_ts(task)


def copy_addon(key: str, run_dir: Path) -> list:
    src_root = TEMPLATES / key
    copied = []
    for path in sorted(src_root.rglob("*")):
        if not path.is_file() or path.name == "addon.json":
            continue
        rel = path.relative_to(src_root)
        dest = run_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        copied.append(str(rel))
    return copied


def packages_for(keys: list) -> list:
    pkgs = []
    for key in keys:
        spec = json.loads((TEMPLATES / key / "addon.json").read_text(encoding="utf-8"))
        for pkg in spec.get("packages", []):
            if pkg not in pkgs:
                pkgs.append(pkg)
    return pkgs


def install(run_dir: Path, pkgs: list) -> int:
    if not pkgs:
        return 0
    # Same clean npm environment run.sh gives its installs: npm 11 refuses allow-scripts from the user config.
    env = {k: v for k, v in os.environ.items() if not k.startswith("npm_")}
    env.update({"NPM_CONFIG_USERCONFIG": "/dev/null", "CI": "1", "EXPO_OFFLINE": "1"})
    result = subprocess.run(["npx", "expo", "install", *pkgs], cwd=run_dir, env=env,
                            capture_output=True, text=True, timeout=900)
    (run_dir / "data").mkdir(parents=True, exist_ok=True)
    (run_dir / "data" / "addon-install.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    return result.returncode


def main(argv: list) -> int:
    args = [a for a in argv[1:] if a != "--skip-install"]
    skip_install = "--skip-install" in argv
    if len(args) != 2:
        print("usage: apply_addons.py <run_dir> <task.json> [--skip-install]", file=sys.stderr)
        return 2
    run_dir = Path(args[0])
    task = json.loads(Path(args[1]).read_text(encoding="utf-8"))
    choices = addon_placeholders.choices_from(task)

    requested = list(dict.fromkeys(task.get("addons") or []))
    skipped = [k for k in requested if k in NOT_BUILT]
    applied = []
    for key in requested:
        if key in NOT_BUILT:
            continue
        if not (TEMPLATES / key).is_dir():
            raise SystemExit(f"no add-on template for {key}")
        if key == "notifications" and choices["notify"] == "none":
            skipped.append(key)
            continue
        applied.append(key)

    config_dir = run_dir / "src" / "addons"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.ts").write_text(addon_placeholders.config_ts(task), encoding="utf-8")

    files = {key: copy_addon(key, run_dir) for key in applied}
    pkgs = packages_for(applied)
    rc = 0 if skip_install else install(run_dir, pkgs)

    record = {"applied": applied, "skipped": skipped, "files": files,
              "packages": pkgs, "install_rc": rc, "choices": choices}
    (run_dir / "data").mkdir(parents=True, exist_ok=True)
    (run_dir / "data" / "addons-applied.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"add-ons applied: {', '.join(applied) or 'none'}; skipped: {', '.join(skipped) or 'none'}")
    return 1 if rc else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
