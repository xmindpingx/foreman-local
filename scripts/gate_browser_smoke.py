#!/usr/bin/env python3
"""G7 browser smoke gate: load each exported route in headless Chromium and fail on runtime errors.

  gate_browser_smoke.py <dist-dir> [route ...]

Exit 0 when every route renders content and logs no uncaught exception or console error.
Exit 1 otherwise, with the first messages printed. A passing export does not prove the page runs;
this gate does.
"""
import functools
import http.server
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


def serve(dist: pathlib.Path) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(dist))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def check(dist: pathlib.Path, routes) -> list:
    problems = []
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
                # Static export writes /todo as todo.html. A single-page export has only index.html,
                # so other routes load index.html the way an SPA host serves them.
                html = dist / (route.strip("/") + ".html") if route != "/" else dist / "index.html"
                target = "/" + html.name if html.exists() else "/index.html"
                page.goto(base + target, wait_until="load")
                page.wait_for_timeout(1500)
                text = page.evaluate("document.getElementById('root') ? document.getElementById('root').innerText : ''")
                if not text.strip():
                    errors.append("root is empty: nothing rendered")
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
    dist = pathlib.Path(args[0]).resolve()
    routes = args[1:] or DEFAULT_ROUTES
    problems = check(dist, routes)
    if problems:
        print("G7_browser_smoke FAIL")
        for p in problems[:10]:
            print("  " + p)
        return 1
    print(f"G7_browser_smoke PASS ({len(routes)} routes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
