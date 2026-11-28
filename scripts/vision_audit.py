#!/usr/bin/env python3
"""Vision audit: when the wizard's vision option is on, have the vision model read each screenshot
the browser gate saved and write what it sees, judged against the spec, to vision-review.md.

  vision_audit.py <run-dir>

It is an audit, not a gate: it never fails the run. It writes the review so you can read it.
Off (no file written) when task.json has vision_audit false. Errors go into the review file.
"""
import base64
import json
import pathlib
import sys
import urllib.error
import urllib.request

OLLAMA = "http://127.0.0.1:11434/api/generate"
VISION_MODEL = "FM_VISION"


def spec_text(run: pathlib.Path) -> str:
    task = json.loads((run / "data" / "task.json").read_text())
    feature = str(task.get("feature_logic") or "").strip()
    return f"Goal: {task.get('goal') or ''}\nFeatures: {feature or '(none)'}"


def ask(image: pathlib.Path, spec: str) -> str:
    prompt = (
        "This is a screenshot of a mobile app running in a web browser. The app should do this:\n"
        f"{spec}\n\n"
        "Describe what is visible. Say whether the expected features appear, and whether anything "
        "looks broken, blank, overlapping, or still the starter template. Be short and specific."
    )
    body = json.dumps({
        "model": VISION_MODEL,
        "prompt": prompt,
        "images": [base64.b64encode(image.read_bytes()).decode()],
        "stream": False,
    }).encode()
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read()).get("response", "").strip()


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    run = pathlib.Path(args[0]).resolve()
    task = json.loads((run / "data" / "task.json").read_text())
    if not task.get("vision_audit", True):
        print("vision audit off")
        return 0
    shots = sorted((run / "shots").glob("*.png")) if (run / "shots").exists() else []
    out = run / "vision-review.md"
    if not shots:
        out.write_text("# Vision review\n\nNo screenshots were saved, so nothing was reviewed.\n")
        print("vision audit: no screenshots")
        return 0
    spec = spec_text(run)
    lines = ["# Vision review", "", f"Model: {VISION_MODEL}. Audit only; it does not change the gate result.", ""]
    for shot in shots:
        lines.append(f"## {shot.stem}")
        try:
            lines.append(ask(shot, spec))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            lines.append(f"Vision model unavailable: {exc}")
        lines.append("")
    out.write_text("\n".join(lines))
    print(f"vision audit: wrote {out.name} for {len(shots)} screenshot(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
