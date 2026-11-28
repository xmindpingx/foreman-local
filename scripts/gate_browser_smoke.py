#!/usr/bin/env python3
"""G9 browser smoke gate: load each exported route in headless Chromium and fail on runtime errors.

  gate_browser_smoke.py <dist-dir> [route ...]

Exit 0 when every route renders content and logs no uncaught exception or console error.
Exit 1 otherwise, with the first messages printed. A passing export does not prove the page runs;
this gate does.
"""
import functools
import http.server
import os
import pathlib
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright

DEFAULT_ROUTES = ["/", "/todo", "/settings"]
CHROME_CANDIDATES = ["/usr/bin/google-chrome", "/snap/bin/chromium"]


def chrome_path():
    for c in CHROME_CANDIDATES:
        if pathlib.Path(c).exists():
            return c
    return shutil.which("chromium") or None


class SpaHandler(http.server.SimpleHTTPRequestHandler):
    """Serve the file when it exists, else the route's .html, else index.html, like an SPA host.
    Requests for missing asset files (a dot in the last segment) stay 404 so broken bundles still fail."""

    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        mapped = super().translate_path(clean)
        if os.path.exists(mapped):
            return mapped
        rel = clean.strip("/")
        if rel and os.path.exists(os.path.join(self.directory, rel + ".html")):
            return os.path.join(self.directory, rel + ".html")
        if rel and "." in os.path.basename(rel):
            return mapped
        return os.path.join(self.directory, "index.html")


def serve(dist: pathlib.Path) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(SpaHandler, directory=str(dist))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def check(dist: pathlib.Path, routes, shots: pathlib.Path | None = None) -> list:
    problems = []
    if shots is not None:
        shots.mkdir(parents=True, exist_ok=True)
    srv = serve(dist)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome_path(), args=["--no-sandbox"])
            for route in routes:
                page = browser.new_page()
                errors = []
                page.on("pageerror", lambda e, errs=errors: errs.append(f"uncaught: {e}"))
                page.on(
                    "console",
                    lambda m, errs=errors: errs.append(f"console: {m.text}") if m.type == "error" else None,
                )
                # Load the route's own URL. SpaHandler serves the page for it, so expo-router sees the real path.
                page.goto(base + route, wait_until="load")
                page.wait_for_timeout(1500)
                if shots is not None:  # saved for the vision audit (scripts/vision_audit.py); not a gate by itself
                    name = "home" if route == "/" else route.strip("/").replace("/", "_")
                    page.screenshot(path=str(shots / (name + ".png")), full_page=True)
                text = page.evaluate("document.getElementById('root') ? document.getElementById('root').innerText : ''")
                if not text.strip():
                    errors.append("root is empty: nothing rendered")
                if "Unmatched Route" in text or "Page could not be found" in text:
                    errors.append("route not found: expo-router shows its not-found page (wrong entry or route)")
                for e in errors:
                    problems.append(f"{route}: {e.splitlines()[0][:200]}")
                page.close()
            browser.close()
    finally:
        srv.shutdown()
    return problems


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    shots = None
    if "--shots" in args:
        i = args.index("--shots")
        shots = pathlib.Path(args[i + 1]).resolve()
        args = args[:i] + args[i + 2:]
    dist = pathlib.Path(args[0]).resolve()
    routes = args[1:] or DEFAULT_ROUTES
    problems = check(dist, routes, shots)
    if problems:
        print("G9_browser_smoke FAIL")
        for p in problems[:10]:
            print("  " + p)
        return 1
    print(f"G9_browser_smoke PASS ({len(routes)} routes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
