"""Detect react / react-dom version mismatches in a run folder.

A mismatch (installed react differs from installed react-dom, or node_modules
disagrees with the react-dom pinned in package.json) gives the web export
"Minified React error #527". Run this before a gate; exit 1 when a problem is found.
"""
import json
import pathlib
import sys


def _installed(run, name):
    p = run / "node_modules" / name / "package.json"
    try:
        return json.loads(p.read_text()).get("version")
    except Exception:
        return None


def _declared(run, name):
    try:
        deps = json.loads((run / "package.json").read_text()).get("dependencies", {})
    except Exception:
        return None
    v = deps.get(name)
    return v.lstrip("^~") if v else None


def problems(run):
    run = pathlib.Path(run)
    found = []
    react = _installed(run, "react")
    react_dom = _installed(run, "react-dom")
    if react and react_dom and react != react_dom:
        found.append(f"react {react} does not match react-dom {react_dom}")
    dom_declared = _declared(run, "react-dom")
    if react_dom and dom_declared and react_dom != dom_declared:
        found.append(f"installed react-dom {react_dom} does not match package.json {dom_declared}")
    react_declared = _declared(run, "react")
    if react and react_declared and react != react_declared and react_declared.count(".") == 2:
        found.append(f"installed react {react} does not match package.json {react_declared}")
    return found


def main(argv):
    if len(argv) != 2:
        print("usage: react_check.py <run folder>", file=sys.stderr)
        return 2
    found = problems(argv[1])
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
