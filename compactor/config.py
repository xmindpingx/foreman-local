"""Config loading for the compaction router. Defaults are committed; live copies are gitignored."""
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(os.environ.get("FM_ROOT") or Path(__file__).resolve().parent.parent)
CONFIG_DIR = ROOT / "config"
LIVE_DIR = CONFIG_DIR / "live"
DATA_DIR = ROOT / "data"


def _merge(base, extra):
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load(name):
    default = json.loads((CONFIG_DIR / f"{name}.default.json").read_text(encoding="utf-8"))
    live = LIVE_DIR / f"{name}.json"
    if live.is_file():
        return _merge(default, json.loads(live.read_text(encoding="utf-8")))
    return default


def save_live(name, value):
    """Atomic write of a live config file (mode 0600)."""
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=LIVE_DIR, prefix=f".{name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(value, fh, indent=2)
        fh.write("\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, LIVE_DIR / f"{name}.json")
