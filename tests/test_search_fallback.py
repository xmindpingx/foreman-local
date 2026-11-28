import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import search_fallback  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_off_gives_no_brief():
    assert search_fallback.brief({"boilerplate": "rnr-starter"}) == ""


def test_starter_without_a_pair_gives_no_brief():
    assert search_fallback.brief({"search_fallback_starter": True, "boilerplate": "expo-default"}) == ""


def test_rnr_points_to_obytes_and_obytes_points_to_rnr():
    rnr = search_fallback.brief({"search_fallback_starter": True, "boilerplate": "rnr-starter"})
    obytes = search_fallback.brief({"search_fallback_starter": True, "boilerplate": "obytes"})
    assert "Obytes" in rnr and "rnr-starter" not in rnr.split("look for it in")[1].split("before")[0]
    assert "rnr-starter" in obytes and "Obytes" not in obytes.split("look for it in")[1].split("before")[0]


def test_brief_asks_for_license_and_a_record():
    text = search_fallback.brief({"search_fallback_starter": True, "boilerplate": "obytes"})
    assert "license" in text and "data/steps.md" in text


def test_cli_prints_the_brief(tmp_path):
    f = tmp_path / "task.json"
    f.write_text(json.dumps({"search_fallback_starter": True, "boilerplate": "rnr-starter"}), encoding="utf-8")
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "search_fallback.py"), "--brief", str(f)],
                         capture_output=True, text=True, check=True).stdout
    assert "Search fallback" in out
